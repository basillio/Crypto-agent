"""Таблицы базы данных.

users  — пользователи бота (у каждого свои уровни, они изолированы друг от друга)
levels — ценовые уровни, за которыми следим
events — история сработавших сигналов
macro_subscriptions — кто подписан на макро-события (ФРС, CPI и т.п.)
user_settings — личные настройки из меню /settings
"""
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Level(Base):
    __tablename__ = "levels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)   # например NEARUSDT
    price: Mapped[float] = mapped_column(Float)                    # сам уровень
    zone_pct: Mapped[float] = mapped_column(Float)                 # зона допуска, %
    timeframe: Mapped[str | None] = mapped_column(String(8))       # 4h / 1d / 1w — понадобится на этапе 2
    side: Mapped[str] = mapped_column(String(8))                   # где цена относительно уровня: above / below
    armed: Mapped[bool] = mapped_column(Boolean, default=True)     # «взведён» ли уровень (готов дать сигнал)
    active: Mapped[bool] = mapped_column(Boolean, default=True)    # False = удалён пользователем
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    level_id: Mapped[int | None] = mapped_column(ForeignKey("levels.id"))
    symbol: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(16))                  # touch_from_below / cross_up / ...
    price: Mapped[float] = mapped_column(Float)                    # цена в момент сигнала
    level_price: Mapped[float | None] = mapped_column(Float)
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MacroSubscription(Base):
    __tablename__ = "macro_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserSettings(Base):
    """Личные настройки. Строка создаётся при первом обращении, значения по умолчанию — из .env."""
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    # ценовые алерты
    alerts_paused: Mapped[bool] = mapped_column(Boolean, default=False)   # True = уровни молчат
    zone_pct: Mapped[float] = mapped_column(Float)                         # зона для НОВЫХ уровней
    # макро
    macro_countries: Mapped[str] = mapped_column(String(64))               # "USD,EUR"
    macro_impacts: Mapped[str] = mapped_column(String(32))                 # "High" или "High,Medium"
    remind_min: Mapped[int] = mapped_column(Integer)                       # 0 = не напоминать
    digest_hour: Mapped[int] = mapped_column(Integer)                      # -1 = без сводки
    reaction_min: Mapped[int] = mapped_column(Integer)                     # 0 = без отчёта
    reaction_my_coins: Mapped[bool] = mapped_column(Boolean, default=True)

    def countries(self) -> set[str]:
        return {c for c in self.macro_countries.split(",") if c}

    def impacts(self) -> set[str]:
        return {i for i in self.macro_impacts.split(",") if i}
