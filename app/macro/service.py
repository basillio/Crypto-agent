"""Макро-анонсер: утренняя сводка, напоминание перед событием и отчёт о реакции рынка после.

У каждого пользователя свои настройки (меню /settings): страны, важность, время сводки,
за сколько минут напоминать, через сколько минут присылать отчёт.

Как устроено:
- раз в час скачиваем фид целиком (все страны и важность);
- раз в минуту tick() проходит по подписчикам и решает, кому что пора отправить.
  Чтобы не отправить одно и то же дважды, помним ключи отправленного в self.sent.
"""
import logging
from datetime import date, datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app import config
from app.db import repo
from app.db.models import UserSettings
from app.exchange.binance import BinanceClient
from app.macro.feed import fetch_raw, parse_events
from app.macro.reaction import Reaction, calc_reaction, format_reaction, minute_start_ms

log = logging.getLogger(__name__)
TZ = ZoneInfo(config.TIMEZONE)
LATE_WINDOW = timedelta(minutes=5)  # если бот «проспал» момент (перезапуск), догоняем в течение 5 мин


# ---------- Форматирование ----------
def format_event(e: dict) -> str:
    return (f'🕐 <b>{e["time"]:%H:%M}</b> — {e["country"]} {escape(e["title"])}\n'
            f'    прогноз: {escape(e["forecast"])} | было: {escape(e["previous"])}')


def format_day(day: date, events: list[dict]) -> str:
    if not events:
        return f"📅 {day:%d.%m}: важных событий нет."
    lines = [f"📅 <b>Важные события на {day:%d.%m}</b> (время {config.TIMEZONE}):", ""]
    lines += [format_event(e) for e in events]
    return "\n".join(lines)


def is_due(due: datetime, now: datetime) -> bool:
    """Пора ли отправлять: момент наступил, но прошло не больше LATE_WINDOW."""
    return due <= now < due + LATE_WINDOW


# ---------- Сервис ----------
class MacroService:
    def __init__(self) -> None:
        self.bot: Bot | None = None
        self.client: BinanceClient | None = None
        self.scheduler = AsyncIOScheduler(timezone=TZ)
        self.events: list[dict] = []   # ВСЕ события недели, фильтруем под каждого пользователя
        self.sent: set[tuple] = set()  # что уже отправлено

    # --- данные ---
    async def refresh(self) -> None:
        try:
            raw = await fetch_raw()
        except Exception as e:
            log.warning("Не удалось обновить макро-фид: %s (оставляем старые данные)", e)
            return
        self.events = parse_events(raw, None, None, TZ)
        log.info("Макро-событий загружено: %d", len(self.events))

    def events_for(self, st: UserSettings, day: date | None = None) -> list[dict]:
        """События под настройки пользователя (страны + важность), опционально за один день."""
        countries, impacts = st.countries(), st.impacts()
        return [e for e in self.events
                if e["country"] in countries and e["impact"] in impacts
                and (day is None or e["time"].date() == day)]

    def today_text(self, st: UserSettings) -> str:
        today = datetime.now(TZ).date()
        return format_day(today, self.events_for(st, today))

    def week_text(self, st: UserSettings) -> str:
        today = datetime.now(TZ).date()
        days = sorted({e["time"].date() for e in self.events_for(st) if e["time"].date() >= today})
        if not days:
            return "📅 До конца недели важных событий нет."
        return "\n\n".join(format_day(d, self.events_for(st, d)) for d in days)

    # --- отправка ---
    async def _send(self, tg_id: int, text: str) -> None:
        try:
            await self.bot.send_message(tg_id, text)
        except Exception as e:  # заблокировал бота и т.п. — не роняем рассылку
            log.warning("Макро: не отправилось %s: %s", tg_id, e)

    async def _reaction(self, symbol: str, event: dict, minutes: int,
                        cache: dict) -> Reaction | None:
        """Реакция одной монеты. cache — чтобы для разных пользователей не качать свечи повторно."""
        key = (symbol, event["id"], minutes)
        if key not in cache:
            try:
                klines = await self.client.get_klines(symbol, "1m", minute_start_ms(event["time"]), minutes)
                cache[key] = calc_reaction(symbol, klines)
            except Exception as e:
                log.warning("Макро: нет свечей %s: %s", symbol, e)
                cache[key] = None
        return cache[key]

    async def build_after_report(self, event: dict, st: UserSettings, my_coins: list[str],
                                 cache: dict) -> str | None:
        lines = [
            f"📊 <b>Итоги: {event['country']} {escape(event['title'])}</b> ({event['time']:%H:%M})",
            f"Прогноз: {escape(event['forecast'])} | было: {escape(event['previous'])}",
            "",
            f"<b>Реакция за {st.reaction_min} мин:</b>",
        ]
        found = False
        for s in config.MACRO_REACTION_SYMBOLS:
            r = await self._reaction(s, event, st.reaction_min, cache)
            if r:
                lines.append(format_reaction(r))
                found = True
        if st.reaction_my_coins:
            mine = [s for s in my_coins if s not in config.MACRO_REACTION_SYMBOLS]
            mine = mine[:config.MACRO_REACTION_USER_COINS]
            mine_lines = [format_reaction(r) for s in mine
                          if (r := await self._reaction(s, event, st.reaction_min, cache))]
            if mine_lines:
                lines += ["", "<b>Твои монеты:</b>", *mine_lines]
                found = True
        return "\n".join(lines) if found else None  # Binance ничего не дал — не шлём пустой отчёт

    async def tick(self) -> None:
        """Раз в минуту: кому пора сводку, напоминание или отчёт."""
        now = datetime.now(TZ)
        cache: dict = {}
        for tg_id, st, coins in await repo.macro_subscribers_full():
            # утренняя сводка
            if st.digest_hour >= 0 and now.hour == st.digest_hour and now.minute < LATE_WINDOW.seconds // 60:
                key = ("digest", tg_id, now.date())
                if key not in self.sent:
                    self.sent.add(key)
                    todays = self.events_for(st, now.date())
                    if todays:  # в пустые дни не спамим
                        await self._send(tg_id, format_day(now.date(), todays))

            for e in self.events_for(st):
                # напоминание до события
                if st.remind_min > 0:
                    key = ("remind", tg_id, e["id"], st.remind_min)
                    if key not in self.sent and is_due(e["time"] - timedelta(minutes=st.remind_min), now):
                        self.sent.add(key)
                        await self._send(tg_id, f"⏰ Через {st.remind_min} мин:\n{format_event(e)}")
                # отчёт после (+1 мин, чтобы последняя минутная свеча закрылась)
                if st.reaction_min > 0:
                    key = ("after", tg_id, e["id"], st.reaction_min)
                    if key not in self.sent and is_due(e["time"] + timedelta(minutes=st.reaction_min + 1), now):
                        self.sent.add(key)
                        text = await self.build_after_report(e, st, coins, cache)
                        if text:
                            await self._send(tg_id, text)

    def _cleanup_sent(self) -> None:
        """Раз в сутки забываем старые отметки, чтобы множество не росло бесконечно."""
        week_ago = datetime.now(TZ).date() - timedelta(days=7)
        ids_now = {e["id"] for e in self.events}
        self.sent = {k for k in self.sent
                     if (k[0] == "digest" and k[2] >= week_ago) or (k[0] != "digest" and k[2] in ids_now)}

    async def _safe_tick(self) -> None:
        try:
            await self.tick()
        except Exception:
            log.exception("Макро: ошибка в tick")

    # --- запуск / остановка ---
    async def start(self, bot: Bot, client: BinanceClient) -> None:
        self.bot = bot
        self.client = client
        await self.refresh()
        self.scheduler.add_job(self.refresh, "interval", hours=1, id="macro_refresh")
        self.scheduler.add_job(self._safe_tick, "cron", second=5, id="macro_tick")  # каждую минуту
        self.scheduler.add_job(self._cleanup_sent, "cron", hour=3, id="macro_cleanup")
        self.scheduler.start()
        log.info("Макро-анонсер запущен")

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)


macro = MacroService()
