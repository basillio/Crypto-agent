"""Источник макро-событий: бесплатный JSON-фид ForexFactory.

Фид отдаёт только текущую неделю: есть прогноз и предыдущее значение,
фактической цифры нет (её добавим следующим шагом).
parse_events — чистая функция без сети, её легко тестировать.
"""
from datetime import datetime, tzinfo

import aiohttp

FEED_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


def parse_events(raw: list[dict], countries: set[str] | None, impacts: set[str] | None,
                 tz: tzinfo) -> list[dict]:
    """Оставляем только нужные страны и важность (None = все), время переводим в нужный пояс."""
    result = []
    for item in raw:
        if countries is not None and item.get("country") not in countries:
            continue
        if impacts is not None and item.get("impact") not in impacts:
            continue
        try:
            dt = datetime.fromisoformat(item["date"]).astimezone(tz)
        except (KeyError, ValueError, TypeError):
            continue
        result.append({
            "id": f'macro|{item.get("title", "")}|{item["date"]}',
            "title": item.get("title", "?"),
            "country": item["country"],
            "impact": item.get("impact", ""),
            "time": dt,
            "forecast": item.get("forecast") or "—",
            "previous": item.get("previous") or "—",
        })
    return sorted(result, key=lambda e: e["time"])


async def fetch_raw() -> list[dict]:
    """Скачивает фид. Фид просит не дёргать его часто — вызываем раз в час."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
        async with session.get(FEED_URL) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)
