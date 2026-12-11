"""Подключение к базе. Один и тот же код работает и с SQLite (локально), и с PostgreSQL (Railway)."""
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app import config
from app.db.models import Base


def _normalize_url(url: str) -> str:
    # Railway отдаёт адрес вида postgresql://... — SQLAlchemy нужен async-драйвер asyncpg
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


engine = create_async_engine(_normalize_url(config.DATABASE_URL))
Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db() -> None:
    """Создаёт таблицы, если их ещё нет."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
