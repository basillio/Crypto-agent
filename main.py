"""Точка входа: Telegram-бот + фоновый мониторинг цен + макро-анонсер."""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand

from app import config
from app.bot.handlers import client, denied_router, router
from app.bot.macro_handlers import macro_router
from app.bot.settings_menu import settings_router
from app.db.database import init_db
from app.macro.service import macro
from app.monitor.loop import monitor_forever


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not config.BOT_TOKEN:
        raise SystemExit("Не задан BOT_TOKEN в .env")

    await init_db()
    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()
    dp.include_routers(router, macro_router, settings_router, denied_router)  # denied_router — последним

    # список команд для кнопки «Меню» слева от поля ввода в Telegram
    await bot.set_my_commands([
        BotCommand(command="settings", description="⚙️ Настройки"),
        BotCommand(command="list", description="Мои уровни"),
        BotCommand(command="add", description="Добавить уровень: /add NEAR 2.5"),
        BotCommand(command="today", description="Макро-события сегодня"),
        BotCommand(command="week", description="Макро-события на неделю"),
        BotCommand(command="history", description="Последние сигналы"),
        BotCommand(command="help", description="Справка"),
    ])

    monitor = asyncio.create_task(monitor_forever(bot, client))
    await macro.start(bot, client)
    try:
        await dp.start_polling(bot)
    finally:
        monitor.cancel()
        macro.stop()
        await client.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
