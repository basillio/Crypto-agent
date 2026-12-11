"""Настройки приложения. Читаются из файла .env (или из переменных окружения на Railway)."""
import os

from dotenv import load_dotenv

load_dotenv()


def _int_list(value: str) -> set[int]:
    return {int(x) for x in value.replace(" ", "").split(",") if x}


BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data.db")
CHECK_INTERVAL: int = int(os.getenv("CHECK_INTERVAL", "30"))
ZONE_PCT: float = float(os.getenv("ZONE_PCT", "0.2"))
MAX_LEVELS_PER_USER: int = int(os.getenv("MAX_LEVELS_PER_USER", "50"))
ALLOWED_USERS: set[int] = _int_list(os.getenv("ALLOWED_USERS", ""))
BINANCE_BASE_URL: str = os.getenv("BINANCE_BASE_URL", "https://api.binance.com")

# --- Макро-анонсер ---
def _str_set(value: str) -> set[str]:
    return {x.strip() for x in value.split(",") if x.strip()}


TIMEZONE: str = os.getenv("TIMEZONE", "Europe/Kyiv")
MACRO_COUNTRIES: set[str] = _str_set(os.getenv("MACRO_COUNTRIES", "USD"))   # USD,EUR,...
MACRO_IMPACTS: set[str] = _str_set(os.getenv("MACRO_IMPACTS", "High"))      # High,Medium,Low
MACRO_REMIND_MIN: int = int(os.getenv("MACRO_REMIND_MIN", "30"))
MACRO_DIGEST_HOUR: int = int(os.getenv("MACRO_DIGEST_HOUR", "8"))
# Через сколько минут после события присылать отчёт о реакции рынка
MACRO_REACTION_MIN: int = int(os.getenv("MACRO_REACTION_MIN", "15"))
# Какие монеты показывать всем в отчёте (плюс монеты из уровней пользователя)
MACRO_REACTION_SYMBOLS: list[str] = [
    s.strip().upper() for s in os.getenv("MACRO_REACTION_SYMBOLS", "BTCUSDT,ETHUSDT").split(",") if s.strip()
]
# Сколько монет из уровней пользователя добавлять в отчёт
MACRO_REACTION_USER_COINS: int = int(os.getenv("MACRO_REACTION_USER_COINS", "5"))
