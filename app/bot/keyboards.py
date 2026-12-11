"""Постоянные кнопки внизу экрана (reply-клавиатура)."""
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_SETTINGS = "⚙️ Настройки"
BTN_LEVELS = "📋 Мои уровни"
BTN_TODAY = "🗓 Сегодня"


def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_LEVELS), KeyboardButton(text=BTN_TODAY)],
                  [KeyboardButton(text=BTN_SETTINGS)]],
        resize_keyboard=True,
    )
