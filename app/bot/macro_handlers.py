"""Команды макро-анонсера."""
from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.bot.handlers import is_allowed
from app.bot.keyboards import BTN_TODAY
from app.db import repo
from app.macro.service import macro

macro_router = Router()
macro_router.message.filter(is_allowed)


@macro_router.message(Command("macro"))
async def cmd_macro(message: Message, command: CommandObject):
    user = await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    arg = (command.args or "").strip().lower()

    if arg == "on":
        await repo.set_macro(user.id, True)
        st = await repo.get_settings(user.id)
        digest = "выкл" if st.digest_hour < 0 else f"{st.digest_hour:02d}:00"
        await message.answer(
            "🗓 Подписал на макро-события.\n"
            f"Страны: {', '.join(sorted(st.countries()))}, сводка: {digest}, "
            f"напоминание: {st.remind_min or 'выкл'} мин, отчёт после: {st.reaction_min or 'выкл'} мин.\n"
            "Поменять — /settings. Отключить — <code>/macro off</code>"
        )
    elif arg == "off":
        await repo.set_macro(user.id, False)
        await message.answer("Макро-оповещения выключены. Включить: <code>/macro on</code>")
    else:
        status = "✅ включены" if await repo.is_macro_subscribed(user.id) else "❌ выключены"
        await message.answer(
            f"Макро-оповещения: {status}\n"
            "<code>/macro on</code> — включить, <code>/macro off</code> — выключить, /settings — настройки"
        )


@macro_router.message(Command("today"))
@macro_router.message(F.text == BTN_TODAY)
async def cmd_today(message: Message):
    user = await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    await message.answer(macro.today_text(await repo.get_settings(user.id)))


@macro_router.message(Command("week"))
async def cmd_week(message: Message):
    user = await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    await message.answer(macro.week_text(await repo.get_settings(user.id)))
