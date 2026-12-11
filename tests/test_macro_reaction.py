"""Тесты расчёта реакции рынка. Запуск: pytest -q"""
from datetime import datetime, timezone

from app.macro.reaction import calc_reaction, format_reaction, minute_start_ms

# свеча Binance: [open_time, open, high, low, close, ...]
KLINES = [
    [0, "100", "101", "99.5", "100.5"],
    [1, "100.5", "103", "100", "102"],
    [2, "102", "102.5", "98", "101"],
]


def test_reaction_numbers():
    r = calc_reaction("BTCUSDT", KLINES)
    assert r.start == 100 and r.end == 101
    assert round(r.change_pct, 2) == 1.0
    assert round(r.max_up_pct, 2) == 3.0
    assert round(r.max_down_pct, 2) == -2.0


def test_no_klines():
    assert calc_reaction("BTCUSDT", []) is None


def test_format_green_and_name():
    text = format_reaction(calc_reaction("NEARUSDT", KLINES))
    assert text.startswith("🟢 <b>NEAR</b> +1.00%")
    assert "100 → 101" in text


def test_small_move_is_neutral():
    flat = [[0, "100", "100.1", "99.9", "100.1"]]
    assert format_reaction(calc_reaction("BTCUSDT", flat)).startswith("⚪")


def test_minute_start_drops_seconds():
    dt = datetime(2026, 12, 16, 19, 0, 42, tzinfo=timezone.utc)
    assert minute_start_ms(dt) == int(datetime(2026, 12, 16, 19, 0, tzinfo=timezone.utc).timestamp()) * 1000
