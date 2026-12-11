"""Команды бота."""
from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from app import config
from app.bot.keyboards import BTN_LEVELS, main_keyboard
from app.db import repo
from app.exchange.binance import BinanceClient, normalize_symbol
from app.monitor.checker import side_of
from app.notifier import base_asset, fmt_price

router = Router()
denied_router = Router()  # сюда попадают те, кого нет в ALLOWED_USERS
client = BinanceClient()


def is_allowed(message: Message) -> bool:
    return not config.ALLOWED_USERS or message.from_user.id in config.ALLOWED_USERS


router.message.filter(is_allowed)

HELP = (
    "<b>📈 Ценовые уровни</b>\n"
    "/add NEAR 2.5 — добавить уровень\n"
    "/list — мои уровни\n"
    "/del 3 — удалить уровень №3\n"
    "/history — последние сигналы\n\n"
    "<b>🗓 Макро-события</b> (ФРС, CPI, NFP…)\n"
    "/macro on | off — включить / выключить оповещения\n"
    "/today — события на сегодня\n"
    "/week — события до конца недели\n"
    "После события — отчёт: как отреагировали BTC, ETH и твои монеты.\n\n"
    "⚙️ /settings — настройки: пауза алертов, зона уровня, страны, время сводки и напоминаний\n"
    "/help — эта справка\n\n"
    "Сигнал по уровню приходит, когда цена входит в зону вокруг уровня (по умолчанию "
    f"±{config.ZONE_PCT}%), и второй — если уровень пробит."
)


@router.message(CommandStart())
async def cmd_start(message: Message):
    await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    await message.answer("Привет! Я слежу за ценами альткоинов на Binance Spot и за важными макро-событиями.\n\n" + HELP,
                         reply_markup=main_keyboard())


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(HELP, reply_markup=main_keyboard())


@router.message(Command("add"))
async def cmd_add(message: Message, command: CommandObject):
    args = (command.args or "").split()
    if len(args) != 2:
        await message.answer("Формат: <code>/add NEAR 2.5</code>")
        return

    symbol = normalize_symbol(args[0])
    try:
        level = float(args[1].replace(",", "."))
        assert level > 0
    except (ValueError, AssertionError):
        await message.answer("Уровень должен быть положительным числом, например 2.5")
        return

    user = await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    if await repo.count_levels(user.id) >= config.MAX_LEVELS_PER_USER:
        await message.answer(f"Лимит — {config.MAX_LEVELS_PER_USER} уровней. Удали лишние через /del")
        return

    price = await client.get_price(symbol)
    if price is None:
        await message.answer(f"Пары <b>{symbol}</b> нет на Binance Spot 🤷")
        return

    settings = await repo.get_settings(user.id)
    lvl = await repo.add_level(user.id, symbol, level, settings.zone_pct, side_of(price, level))
    diff = (level - price) / price * 100
    await message.answer(
        f"✅ Уровень #{lvl.id}: <b>{base_asset(symbol)}</b> {fmt_price(level)}\n"
        f"Сейчас цена {fmt_price(price)} (до уровня {diff:+.2f}%)"
    )


@router.message(Command("list"))
@router.message(F.text == BTN_LEVELS)
async def cmd_list(message: Message):
    user = await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    levels = await repo.list_levels(user.id)
    if not levels:
        await message.answer("Уровней пока нет. Добавь: <code>/add NEAR 2.5</code>")
        return

    prices = await client.get_all_prices()
    lines = ["<b>Мои уровни</b>"]
    for lv in levels:
        p = prices.get(lv.symbol)
        dist = f"{(lv.price - p) / p * 100:+.2f}%" if p else "—"
        lines.append(f"#{lv.id} <b>{base_asset(lv.symbol)}</b> {fmt_price(lv.price)} (до уровня {dist})")
    await message.answer("\n".join(lines))


@router.message(Command("del"))
async def cmd_del(message: Message, command: CommandObject):
    if not command.args or not command.args.strip().lstrip("#").isdigit():
        await message.answer("Формат: <code>/del 3</code> (номер смотри в /list)")
        return
    user = await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    ok = await repo.delete_level(user.id, int(command.args.strip().lstrip("#")))
    await message.answer("🗑 Удалено" if ok else "Такого уровня у тебя нет")


@router.message(Command("history"))
async def cmd_history(message: Message):
    user = await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    events = await repo.last_events(user.id)
    if not events:
        await message.answer("Сигналов пока не было")
        return
    lines = ["<b>Последние сигналы</b>"]
    for e in events:
        when = e.created_at.strftime("%d.%m %H:%M UTC")
        lines.append(f"{when} — {e.message.splitlines()[0]}")
    await message.answer("\n".join(lines))


@denied_router.message()
async def no_access(message: Message):
    await message.answer(f"⛔ Нет доступа. Твой ID: <code>{message.from_user.id}</code>")
