"""Логика срабатывания уровня. Чистая функция без БД и сети — её легко тестировать.

Как это работает:
- уровень помнит, с какой стороны от него цена (side = above / below);
- пока уровень «взведён» (armed), он ждёт, что цена войдёт в зону ±zone_pct%
  или перепрыгнет уровень целиком (резкое движение между проверками);
- после сигнала уровень «разряжается» и молчит, пока цена не выйдет из зоны —
  так мы не спамим, когда цена пилит вокруг уровня;
- когда цена вышла из зоны, уровень снова взводится. Если вышла с ДРУГОЙ стороны —
  это пробой, шлём второй сигнал. Если с той же (отскок) — молча взводимся.
"""
from dataclasses import dataclass


@dataclass
class CheckResult:
    event: str | None   # None — ничего не произошло
    armed: bool
    side: str


def side_of(price: float, level: float) -> str:
    return "above" if price >= level else "below"


def check_level(level: float, zone_pct: float, armed: bool, side: str, price: float) -> CheckResult:
    zone = level * zone_pct / 100
    in_zone = abs(price - level) <= zone
    current_side = side_of(price, level)

    if armed:
        if in_zone:
            # цена подошла к уровню; side показывает, откуда пришла
            event = "touch_from_below" if side == "below" else "touch_from_above"
            return CheckResult(event, armed=False, side=side)
        if current_side != side:
            # перепрыгнули уровень и зону за одну проверку
            event = "cross_up" if current_side == "above" else "cross_down"
            return CheckResult(event, armed=True, side=current_side)
        return CheckResult(None, armed=True, side=side)

    # уровень разряжен: ждём выхода из зоны
    if in_zone:
        return CheckResult(None, armed=False, side=side)
    if current_side != side:
        event = "cross_up" if current_side == "above" else "cross_down"
        return CheckResult(event, armed=True, side=current_side)
    return CheckResult(None, armed=True, side=current_side)  # отскок
