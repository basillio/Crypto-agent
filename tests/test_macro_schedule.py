"""Тесты «пора ли отправлять» и фильтра событий под настройки пользователя."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.db.models import UserSettings
from app.macro.service import MacroService, is_due

TZ = ZoneInfo("Europe/Kyiv")
T = datetime(2026, 12, 16, 21, 0, tzinfo=TZ)


def test_due_exactly_on_time():
    assert is_due(T, T + timedelta(seconds=5))


def test_not_due_before():
    assert not is_due(T, T - timedelta(minutes=1))


def test_late_but_within_window():
    assert is_due(T, T + timedelta(minutes=4))


def test_too_late():
    assert not is_due(T, T + timedelta(minutes=6))


def test_events_filtered_by_user_settings():
    m = MacroService()
    m.events = [
        {"id": "1", "country": "USD", "impact": "High", "time": T},
        {"id": "2", "country": "USD", "impact": "Medium", "time": T},
        {"id": "3", "country": "EUR", "impact": "High", "time": T},
    ]
    st = UserSettings(macro_countries="USD", macro_impacts="High")
    assert [e["id"] for e in m.events_for(st)] == ["1"]
    st = UserSettings(macro_countries="EUR,USD", macro_impacts="High,Medium")
    assert [e["id"] for e in m.events_for(st)] == ["1", "2", "3"]
