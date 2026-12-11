"""Тексты и кнопки уведомлений."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

EVENT_TEXT = {
    "touch_from_below": "⚡ подошла к уровню снизу",
    "touch_from_above": "⚡ подошла к уровню сверху",
    "cross_up": "🟢 пробила уровень вверх",
    "cross_down": "🔴 пробила уровень вниз",
}


def fmt_price(p: float) -> str:
    """Красиво печатает цену: 2.5 → 2.5, 0.00001234 → 0.00001234."""
    return f"{p:.8f}".rstrip("0").rstrip(".")


def base_asset(symbol: str) -> str:
    return symbol[:-4] if symbol.endswith("USDT") else symbol


def build_message(symbol: str, event: str, level: float, price: float) -> str:
    diff_pct = (price - level) / level * 100
    return (
        f"<b>{base_asset(symbol)}/USDT</b> {EVENT_TEXT.get(event, event)}\n"
        f"Уровень: <code>{fmt_price(level)}</code>\n"
        f"Цена: <code>{fmt_price(price)}</code> ({diff_pct:+.2f}%)"
    )


def chart_buttons(symbol: str) -> InlineKeyboardMarkup:
    tv = f"https://www.tradingview.com/chart/?symbol=BINANCE:{symbol}"
    bn = f"https://www.binance.com/ru/trade/{base_asset(symbol)}_USDT?type=spot"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📈 TradingView", url=tv),
        InlineKeyboardButton(text="🟡 Binance", url=bn),
    ]])
