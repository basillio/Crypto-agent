"""Тесты разбора макро-фида. Запуск: pytest -q"""
from zoneinfo import ZoneInfo

from app.macro.feed import parse_events

KYIV = ZoneInfo("Europe/Kyiv")

RAW = [
    {"title": "FOMC Statement", "country": "USD", "date": "2026-12-16T14:00:00-05:00",
     "impact": "High", "forecast": "", "previous": "4.00%"},
    {"title": "CPI m/m", "country": "USD", "date": "2026-12-10T08:30:00-05:00",
     "impact": "High", "forecast": "0.3%", "previous": "0.2%"},
    {"title": "Retail Sales", "country": "USD", "date": "2026-12-11T08:30:00-05:00",
     "impact": "Medium", "forecast": "0.4%", "previous": "0.1%"},
    {"title": "ECB Rate", "country": "EUR", "date": "2026-12-11T08:15:00-05:00",
     "impact": "High", "forecast": "2.0%", "previous": "2.0%"},
    {"title": "Broken", "country": "USD", "date": "not-a-date", "impact": "High"},
]


def test_filters_by_country_and_impact():
    events = parse_events(RAW, {"USD"}, {"High"}, KYIV)
    assert [e["title"] for e in events] == ["CPI m/m", "FOMC Statement"]  # отсортировано по времени


def test_time_converted_to_kyiv():
    fomc = parse_events(RAW, {"USD"}, {"High"}, KYIV)[-1]
    assert fomc["time"].strftime("%d.%m %H:%M") == "16.12 21:00"


def test_empty_forecast_becomes_dash():
    fomc = parse_events(RAW, {"USD"}, {"High"}, KYIV)[-1]
    assert fomc["forecast"] == "—"


def test_several_countries_and_impacts():
    events = parse_events(RAW, {"USD", "EUR"}, {"High", "Medium"}, KYIV)
    assert len(events) == 4


def test_broken_date_skipped():
    assert all(e["title"] != "Broken" for e in parse_events(RAW, {"USD"}, {"High"}, KYIV))


def test_no_filter_keeps_all_valid():
    events = parse_events(RAW, None, None, KYIV)
    assert len(events) == 4
    assert {e["impact"] for e in events} == {"High", "Medium"}
