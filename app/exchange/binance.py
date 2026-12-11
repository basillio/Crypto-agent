"""Клиент публичного API Binance Spot. Ключи не нужны."""
import aiohttp

from app import config


class BinanceError(Exception):
    pass


def normalize_symbol(raw: str) -> str:
    """'near' -> 'NEARUSDT', 'NEARUSDT' -> 'NEARUSDT', 'near/usdt' -> 'NEARUSDT'."""
    s = raw.upper().replace("/", "").replace("-", "").strip()
    return s if s.endswith("USDT") else s + "USDT"


class BinanceClient:
    def __init__(self, base_url: str = config.BINANCE_BASE_URL):
        self.base_url = base_url
        self._session: aiohttp.ClientSession | None = None

    async def _get(self, path: str, params: dict | None = None):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        async with self._session.get(self.base_url + path, params=params) as resp:
            data = await resp.json(content_type=None)
            if resp.status != 200:
                raise BinanceError(f"HTTP {resp.status}: {data}")
            return data

    async def get_price(self, symbol: str) -> float | None:
        """Цена одной пары. None — если такой пары на Binance нет."""
        try:
            data = await self._get("/api/v3/ticker/price", {"symbol": symbol})
        except BinanceError as e:
            if "Invalid symbol" in str(e):
                return None
            raise
        return float(data["price"])

    async def get_all_prices(self) -> dict[str, float]:
        """Все цены одним запросом: {'NEARUSDT': 2.51, ...}. Дёшево по лимитам и не ломается,
        если какую-то монету делистнули."""
        data = await self._get("/api/v3/ticker/price")
        return {item["symbol"]: float(item["price"]) for item in data}

    async def get_klines(self, symbol: str, interval: str, start_ms: int, limit: int) -> list[list]:
        """Свечи начиная с start_ms. Каждая свеча: [open_time, open, high, low, close, ...]."""
        return await self._get("/api/v3/klines", {
            "symbol": symbol, "interval": interval, "startTime": start_ms, "limit": limit,
        })

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
