"""
Макро-анонсер — шаг 1.
Что умеет:
  /start  — подписаться на оповещения
  /stop   — отписаться
  /today  — важные события на сегодня
  Каждый день в 08:00 по Киеву — сводка на день.
  За 30 минут до события — напоминание.

Источник: бесплатный JSON-фид ForexFactory (только текущая неделя,
есть прогноз и предыдущее значение, фактической цифры нет — это шаг 3).
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv

load_dotenv()

# ---------- Настройки ----------
BOT_TOKEN = os.getenv("BOT_TOKEN")
KYIV = ZoneInfo("Europe/Kyiv")
FEED_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
COUNTRIES = {"USD"}            # какие валюты/страны следим (можно добавить "EUR")
IMPACTS = {"High"}             # важность: "High", "Medium", "Low"
REMIND_BEFORE_MIN = 30         # за сколько минут напоминать
DAILY_DIGEST_HOUR = 8          # во сколько присылать сводку
SUBSCRIBERS_FILE = Path("subscribers.json")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("macro_bot")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler(timezone=KYIV)

events_cache: list[dict] = []  # события недели после фильтрации


# ---------- Подписчики (простой JSON-файл) ----------
def load_subscribers() -> set[int]:
    if SUBSCRIBERS_FILE.exists():
        return set(json.loads(SUBSCRIBERS_FILE.read_text()))
    return set()


def save_subscribers(subs: set[int]) -> None:
    SUBSCRIBERS_FILE.write_text(json.dumps(sorted(subs)))


# ---------- Данные ----------
def parse_events(raw: list[dict]) -> list[dict]:
    """Оставляем только нужные страны и важность, время переводим в Киев."""
    result = []
    for item in raw:
        if item.get("country") not in COUNTRIES or item.get("impact") not in IMPACTS:
            continue
        try:
            dt = datetime.fromisoformat(item["date"]).astimezone(KYIV)
        except (KeyError, ValueError):
            continue
        result.append({
            "id": f'{item["title"]}|{item["date"]}',
            "title": item["title"],
            "country": item["country"],
            "time": dt,
            "forecast": item.get("forecast") or "—",
            "previous": item.get("previous") or "—",
        })
    return sorted(result, key=lambda e: e["time"])


async def refresh_events() -> None:
    """Скачиваем фид. Фид просит не дёргать его часто — обновляем раз в час."""
    global events_cache
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(FEED_URL, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                resp.raise_for_status()
                raw = await resp.json(content_type=None)
    except Exception as e:
        log.warning("Не удалось обновить фид: %s (оставляем старые данные)", e)
        return
    events_cache = parse_events(raw)
    log.info("Загружено событий: %d", len(events_cache))
    schedule_reminders()


def events_for_day(day) -> list[dict]:
    return [e for e in events_cache if e["time"].date() == day]


def format_event(e: dict) -> str:
    return (f'🕐 {e["time"]:%H:%M} — {e["country"]} {e["title"]}\n'
            f'    прогноз: {e["forecast"]} | было: {e["previous"]}')


def format_day(day) -> str:
    items = events_for_day(day)
    if not items:
        return f"📅 {day:%d.%m}: важных событий нет."
    lines = [f"📅 Важные события на {day:%d.%m} (время Киев):", ""]
    lines += [format_event(e) for e in items]
    return "\n".join(lines)


# ---------- Рассылка ----------
async def broadcast(text: str) -> None:
    for chat_id in load_subscribers():
        try:
            await bot.send_message(chat_id, text)
        except Exception as e:
            log.warning("Не отправилось %s: %s", chat_id, e)


async def send_daily_digest() -> None:
    await broadcast(format_day(datetime.now(KYIV).date()))


async def send_reminder(event: dict) -> None:
    await broadcast(f"⏰ Через {REMIND_BEFORE_MIN} мин:\n{format_event(event)}")


def schedule_reminders() -> None:
    """Для каждого будущего события ставим разовую задачу-напоминание.
    replace_existing=True — если время в фиде сдвинули, задача обновится."""
    now = datetime.now(KYIV)
    for e in events_cache:
        remind_at = e["time"] - timedelta(minutes=REMIND_BEFORE_MIN)
        if remind_at > now:
            scheduler.add_job(send_reminder, "date", run_date=remind_at,
                              args=[e], id=e["id"], replace_existing=True)


# ---------- Команды ----------
@dp.message(Command("start"))
async def cmd_start(message: Message):
    subs = load_subscribers()
    subs.add(message.chat.id)
    save_subscribers(subs)
    await message.answer(
        "Подписал на макро-события 📈\n"
        f"Сводка каждый день в {DAILY_DIGEST_HOUR:02d}:00, напоминание "
        f"за {REMIND_BEFORE_MIN} мин до события.\n/today — события на сегодня, /stop — отписаться."
    )


@dp.message(Command("stop"))
async def cmd_stop(message: Message):
    subs = load_subscribers()
    subs.discard(message.chat.id)
    save_subscribers(subs)
    await message.answer("Отписал. Вернуться — /start")


@dp.message(Command("today"))
async def cmd_today(message: Message):
    await message.answer(format_day(datetime.now(KYIV).date()))


# ---------- Запуск ----------
async def main():
    await refresh_events()
    scheduler.add_job(refresh_events, "interval", hours=1)
    scheduler.add_job(send_daily_digest, "cron", hour=DAILY_DIGEST_HOUR, minute=0)
    scheduler.start()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
