"""Тесты логики уровней. Запуск: pytest -q"""
from app.monitor.checker import check_level, side_of

LEVEL, ZONE = 100.0, 0.2  # зона ±0.2 → [99.8; 100.2]


def run(prices, side=None, armed=True):
    """Прогоняет серию цен, возвращает список событий (None убраны)."""
    side = side or side_of(prices[0], LEVEL)
    events = []
    for p in prices:
        r = check_level(LEVEL, ZONE, armed, side, p)
        armed, side = r.armed, r.side
        if r.event:
            events.append(r.event)
    return events


def test_far_from_level_no_signal():
    assert run([95, 96, 97]) == []


def test_touch_from_below():
    assert run([99, 99.9]) == ["touch_from_below"]


def test_touch_from_above():
    assert run([101, 100.1]) == ["touch_from_above"]


def test_no_spam_while_price_saws_in_zone():
    assert run([99, 99.9, 100.1, 99.85, 100.15, 99.9]) == ["touch_from_below"]


def test_touch_then_breakout_up():
    assert run([99, 99.9, 100.5]) == ["touch_from_below", "cross_up"]


def test_touch_then_bounce_no_second_signal():
    assert run([99, 99.9, 99.5]) == ["touch_from_below"]


def test_bounce_rearms_level():
    assert run([99, 99.9, 99.5, 99.9]) == ["touch_from_below", "touch_from_below"]


def test_gap_over_level_in_one_tick():
    assert run([99, 101]) == ["cross_up"]


def test_gap_down():
    assert run([101, 98]) == ["cross_down"]


def test_exact_level_price_is_touch():
    assert run([99, 100]) == ["touch_from_below"]
