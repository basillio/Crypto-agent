"""Реакция рынка на макро-событие: как изменилась цена монеты с момента события.

Чистые функции без сети — их легко тестировать.
Берём минутные свечи Binance начиная с минуты события:
  цена «до» = open первой свечи (цена ровно в момент выхода новости),
  цена «после» = close последней свечи,
  плюс максимум и минимум за это время — видно, был ли резкий прострел.
"""
from dataclasses import dataclass
from datetime import datetime

from app.notifier import base_asset, fmt_price


@dataclass
class Reaction:
    symbol: str
    start: float
    end: float
    high: float
    low: float

    @property
    def change_pct(self) -> float:
        return (self.end - self.start) / self.start * 100

    @property
    def max_up_pct(self) -> float:
        return (self.high - self.start) / self.start * 100

    @property
    def max_down_pct(self) -> float:
        return (self.low - self.start) / self.start * 100


def minute_start_ms(dt: datetime) -> int:
    """Начало минуты события в миллисекундах (Binance ждёт время в мс)."""
    return int(dt.replace(second=0, microsecond=0).timestamp()) * 1000


def calc_reaction(symbol: str, klines: list[list]) -> Reaction | None:
    """klines — свечи Binance: [open_time, open, high, low, close, ...]."""
    if not klines:
        return None
    return Reaction(
        symbol=symbol,
        start=float(klines[0][1]),
        end=float(klines[-1][4]),
        high=max(float(k[2]) for k in klines),
        low=min(float(k[3]) for k in klines),
    )


def arrow(pct: float) -> str:
    if pct >= 0.3:
        return "🟢"
    if pct <= -0.3:
        return "🔴"
    return "⚪"


def format_reaction(r: Reaction) -> str:
    return (f"{arrow(r.change_pct)} <b>{base_asset(r.symbol)}</b> {r.change_pct:+.2f}% "
            f"({fmt_price(r.start)} → {fmt_price(r.end)}), "
            f"размах {r.max_down_pct:+.2f}% / {r.max_up_pct:+.2f}%")
