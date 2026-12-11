"""Фоновый цикл: раз в CHECK_INTERVAL секунд берёт цены и проверяет все активные уровни."""
import asyncio
import logging

from aiogram import Bot
from sqlalchemy import select

from app import config
from app.db import repo
from app.db.database import Session
from app.db.models import Event, Level, User
from app.exchange.binance import BinanceClient
from app.monitor.checker import check_level
from app.notifier import build_message, chart_buttons

log = logging.getLogger(__name__)


async def check_once(bot: Bot, client: BinanceClient) -> None:
    prices = await client.get_all_prices()   # один запрос на все монеты сразу

    paused = await repo.paused_user_ids()     # у кого алерты на паузе
    to_send: list[tuple[int, str, str]] = []  # (tg_id, текст, symbol)
    async with Session() as s:
        rows = await s.execute(
            select(Level, User.tg_id).join(User, User.id == Level.user_id).where(Level.active)
        )
        for level, tg_id in rows:
            price = prices.get(level.symbol)
            if price is None:
                continue  # монеты нет в ответе (делистинг и т.п.)

            r = check_level(level.price, level.zone_pct, level.armed, level.side, price)
            level.armed, level.side = r.armed, r.side

            # на паузе состояние уровня всё равно обновляем — чтобы после паузы не прилетела пачка старых сигналов
            if r.event and level.user_id not in paused:
                text = build_message(level.symbol, r.event, level.price, price)
                s.add(Event(user_id=level.user_id, level_id=level.id, symbol=level.symbol,
                            kind=r.event, price=price, level_price=level.price, message=text))
                to_send.append((tg_id, text, level.symbol))
        await s.commit()  # сначала сохраняем состояние, потом шлём — чтобы не задублировать сигнал

    for tg_id, text, symbol in to_send:
        try:
            await bot.send_message(tg_id, text, reply_markup=chart_buttons(symbol))
        except Exception as e:  # пользователь заблокировал бота и т.п. — не роняем цикл
            log.warning("Не удалось отправить %s: %s", tg_id, e)


async def monitor_forever(bot: Bot, client: BinanceClient) -> None:
    log.info("Мониторинг запущен, интервал %s c", config.CHECK_INTERVAL)
    while True:
        try:
            await check_once(bot, client)
        except Exception:
            log.exception("Ошибка в цикле мониторинга")  # пишем в лог и продолжаем
        await asyncio.sleep(config.CHECK_INTERVAL)
