"""Меню настроек: /settings или кнопка «⚙️ Настройки».

Меню — это одно сообщение с инлайн-кнопками. При нажатии мы меняем настройку в БД
и перерисовываем это же сообщение (edit_text), чтобы чат не засорялся.

callback_data кнопок:
  m:main / m:alerts / m:macro / m:close — переходы между экранами
  t:<поле>                              — переключатель вкл/выкл
  o:<поле>:<значение>                   — выбор варианта
  c:<страна>                            — добавить/убрать страну
"""
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.bot.handlers import is_allowed
from app.bot.keyboards import BTN_SETTINGS
from app.db import repo
from app.db.models import UserSettings

settings_router = Router()
settings_router.message.filter(is_allowed)
settings_router.callback_query.filter(is_allowed)

# Допустимые варианты. Всё, чего нет в этих списках, игнорируем — нельзя подсунуть мусор в БД.
OPTIONS: dict[str, list] = {
    "zone_pct": [0.1, 0.2, 0.5, 1.0],
    "remind_min": [0, 15, 30, 60],
    "digest_hour": [-1, 7, 8, 9, 10],
    "reaction_min": [0, 5, 15, 30, 60],
    "macro_impacts": ["High", "High,Medium"],
}
TOGGLES = {"alerts_paused", "reaction_my_coins", "macro_on"}
COUNTRIES = ["USD", "EUR", "GBP", "JPY", "CNY"]


# ---------- Отрисовка экранов ----------
def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def _onoff(flag: bool) -> str:
    return "✅" if flag else "❌"


def _choice_row(field: str, current, label) -> list[InlineKeyboardButton]:
    """Ряд кнопок-вариантов; выбранный отмечен точкой."""
    return [_btn(("• " if v == current else "") + label(v), f"o:{field}:{v}") for v in OPTIONS[field]]


def screen_main() -> tuple[str, InlineKeyboardMarkup]:
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [_btn("📈 Ценовые алерты", "m:alerts"), _btn("🗓 Макро-события", "m:macro")],
        [_btn("✖ Закрыть", "m:close")],
    ])
    return "⚙️ <b>Настройки</b>\nВыбери раздел:", kb


def screen_alerts(st: UserSettings) -> tuple[str, InlineKeyboardMarkup]:
    text = (
        "📈 <b>Ценовые алерты</b>\n\n"
        f"Сигналы по уровням: {_onoff(not st.alerts_paused)} "
        f"{'на паузе' if st.alerts_paused else 'включены'}\n"
        f"Зона для новых уровней: ±{st.zone_pct}%\n\n"
        "<i>Зона применяется к уровням, которые добавишь после изменения.</i>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [_btn(("▶️ Снять с паузы" if st.alerts_paused else "⏸ Поставить на паузу"), "t:alerts_paused")],
        [_btn("Зона ±%:", "noop")],
        _choice_row("zone_pct", st.zone_pct, lambda v: f"{v}"),
        [_btn("« Назад", "m:main")],
    ])
    return text, kb


def screen_macro(st: UserSettings, macro_on: bool) -> tuple[str, InlineKeyboardMarkup]:
    countries = st.countries()
    digest = "выкл" if st.digest_hour < 0 else f"{st.digest_hour:02d}:00"
    remind = "выкл" if st.remind_min == 0 else f"за {st.remind_min} мин"
    after = "выкл" if st.reaction_min == 0 else f"через {st.reaction_min} мин"
    text = (
        "🗓 <b>Макро-события</b>\n\n"
        f"Оповещения: {_onoff(macro_on)}\n"
        f"Страны: {', '.join(sorted(countries))}\n"
        f"Важность: {'только High' if st.macro_impacts == 'High' else 'High + Medium'}\n"
        f"Утренняя сводка: {digest}\n"
        f"Напоминание: {remind}\n"
        f"Отчёт о реакции рынка: {after}\n"
        f"Мои монеты в отчёте: {_onoff(st.reaction_my_coins)}"
    )
    rows = [
        [_btn(("🔕 Выключить оповещения" if macro_on else "🔔 Включить оповещения"), "t:macro_on")],
        [_btn("Страны:", "noop")],
        [_btn(("✓ " if c in countries else "") + c, f"c:{c}") for c in COUNTRIES],
        [_btn("Важность:", "noop")],
        _choice_row("macro_impacts", st.macro_impacts, lambda v: "High" if v == "High" else "High+Medium"),
        [_btn("Сводка в:", "noop")],
        _choice_row("digest_hour", st.digest_hour, lambda v: "выкл" if v < 0 else f"{v}:00"),
        [_btn("Напомнить до события, мин:", "noop")],
        _choice_row("remind_min", st.remind_min, lambda v: "выкл" if v == 0 else str(v)),
        [_btn("Отчёт после события, мин:", "noop")],
        _choice_row("reaction_min", st.reaction_min, lambda v: "выкл" if v == 0 else str(v)),
        [_btn(f"{_onoff(st.reaction_my_coins)} Мои монеты в отчёте", "t:reaction_my_coins")],
        [_btn("« Назад", "m:main")],
    ]
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


async def render(user_id: int, screen: str) -> tuple[str, InlineKeyboardMarkup]:
    if screen == "alerts":
        return screen_alerts(await repo.get_settings(user_id))
    if screen == "macro":
        return screen_macro(await repo.get_settings(user_id), await repo.is_macro_subscribed(user_id))
    return screen_main()


# ---------- Обработчики ----------
@settings_router.message(Command("settings"))
@settings_router.message(F.text == BTN_SETTINGS)
async def cmd_settings(message: Message):
    await repo.get_or_create_user(message.from_user.id, message.from_user.username)
    text, kb = screen_main()
    await message.answer(text, reply_markup=kb)


async def _redraw(cb: CallbackQuery, user_id: int, screen: str) -> None:
    text, kb = await render(user_id, screen)
    try:
        await cb.message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest:
        pass  # «message is not modified» — нажали на уже выбранный вариант


@settings_router.callback_query(F.data == "noop")
async def cb_noop(cb: CallbackQuery):
    await cb.answer()  # кнопки-подписи ничего не делают


@settings_router.callback_query(F.data.startswith("m:"))
async def cb_menu(cb: CallbackQuery):
    screen = cb.data[2:]
    if screen == "close":
        await cb.message.delete()
        await cb.answer("Сохранено ✅")
        return
    user = await repo.get_or_create_user(cb.from_user.id, cb.from_user.username)
    await _redraw(cb, user.id, screen)
    await cb.answer()


@settings_router.callback_query(F.data.startswith(("t:", "o:", "c:")))
async def cb_change(cb: CallbackQuery):
    user = await repo.get_or_create_user(cb.from_user.id, cb.from_user.username)
    kind, _, rest = cb.data.partition(":")
    st = await repo.get_settings(user.id)
    screen = "macro"

    if kind == "t" and rest in TOGGLES:
        if rest == "macro_on":
            await repo.set_macro(user.id, not await repo.is_macro_subscribed(user.id))
        else:
            await repo.update_settings(user.id, **{rest: not getattr(st, rest)})
        if rest == "alerts_paused":
            screen = "alerts"

    elif kind == "o":
        field, _, raw = rest.partition(":")
        allowed = OPTIONS.get(field, [])
        value = next((v for v in allowed if str(v) == raw), None)
        if value is None:
            await cb.answer()
            return
        await repo.update_settings(user.id, **{field: value})
        if field == "zone_pct":
            screen = "alerts"

    elif kind == "c" and rest in COUNTRIES:
        countries = st.countries()
        countries ^= {rest}  # был — убираем, не было — добавляем
        if not countries:
            await cb.answer("Нужна хотя бы одна страна", show_alert=True)
            return
        await repo.update_settings(user.id, macro_countries=",".join(sorted(countries)))

    await _redraw(cb, user.id, screen)
    await cb.answer()
