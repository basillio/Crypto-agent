"""Функции работы с данными. Все запросы фильтруются по пользователю — чужие уровни не видны."""
from sqlalchemy import func, select

from app.db.database import Session
from app import config
from app.db.models import Event, Level, MacroSubscription, User, UserSettings


async def get_or_create_user(tg_id: int, username: str | None) -> User:
    async with Session() as s:
        user = await s.scalar(select(User).where(User.tg_id == tg_id))
        if user is None:
            user = User(tg_id=tg_id, username=username)
            s.add(user)
            await s.commit()
        return user


async def count_levels(user_id: int) -> int:
    async with Session() as s:
        return await s.scalar(
            select(func.count()).select_from(Level).where(Level.user_id == user_id, Level.active)
        )


async def add_level(user_id: int, symbol: str, price: float, zone_pct: float, side: str) -> Level:
    async with Session() as s:
        level = Level(user_id=user_id, symbol=symbol, price=price, zone_pct=zone_pct, side=side)
        s.add(level)
        await s.commit()
        return level


async def list_levels(user_id: int) -> list[Level]:
    async with Session() as s:
        rows = await s.scalars(
            select(Level).where(Level.user_id == user_id, Level.active).order_by(Level.symbol, Level.price)
        )
        return list(rows)


async def delete_level(user_id: int, level_id: int) -> bool:
    """Удаляет (деактивирует) уровень, только если он принадлежит этому пользователю."""
    async with Session() as s:
        level = await s.scalar(
            select(Level).where(Level.id == level_id, Level.user_id == user_id, Level.active)
        )
        if level is None:
            return False
        level.active = False
        await s.commit()
        return True


async def last_events(user_id: int, limit: int = 10) -> list[Event]:
    async with Session() as s:
        rows = await s.scalars(
            select(Event).where(Event.user_id == user_id).order_by(Event.created_at.desc()).limit(limit)
        )
        return list(rows)


# ---------- Макро-подписка ----------
async def is_macro_subscribed(user_id: int) -> bool:
    async with Session() as s:
        return await s.scalar(
            select(MacroSubscription.id).where(MacroSubscription.user_id == user_id)
        ) is not None


async def set_macro(user_id: int, enabled: bool) -> None:
    async with Session() as s:
        sub = await s.scalar(select(MacroSubscription).where(MacroSubscription.user_id == user_id))
        if enabled and sub is None:
            s.add(MacroSubscription(user_id=user_id))
        elif not enabled and sub is not None:
            await s.delete(sub)
        await s.commit()


async def macro_subscriber_tg_ids() -> list[int]:
    async with Session() as s:
        rows = await s.scalars(
            select(User.tg_id).join(MacroSubscription, MacroSubscription.user_id == User.id)
        )
        return list(rows)


async def macro_subscribers_with_symbols() -> dict[int, list[str]]:
    """{tg_id: [монеты из его активных уровней]} для всех, кто подписан на макро."""
    async with Session() as s:
        rows = await s.execute(
            select(User.tg_id, Level.symbol)
            .join(MacroSubscription, MacroSubscription.user_id == User.id)
            .outerjoin(Level, (Level.user_id == User.id) & Level.active)
        )
        result: dict[int, list[str]] = {}
        for tg_id, symbol in rows:
            coins = result.setdefault(tg_id, [])
            if symbol and symbol not in coins:
                coins.append(symbol)
        return result


# ---------- Личные настройки ----------
def default_settings(user_id: int) -> UserSettings:
    """Настройки по умолчанию (из .env). Объект ещё не сохранён в БД."""
    return UserSettings(
        user_id=user_id,
        alerts_paused=False,
        zone_pct=config.ZONE_PCT,
        macro_countries=",".join(sorted(config.MACRO_COUNTRIES)),
        macro_impacts=",".join(sorted(config.MACRO_IMPACTS)),
        remind_min=config.MACRO_REMIND_MIN,
        digest_hour=config.MACRO_DIGEST_HOUR,
        reaction_min=config.MACRO_REACTION_MIN,
        reaction_my_coins=True,
    )


async def get_settings(user_id: int) -> UserSettings:
    async with Session() as s:
        st = await s.scalar(select(UserSettings).where(UserSettings.user_id == user_id))
        if st is None:
            st = default_settings(user_id)
            s.add(st)
            await s.commit()
        return st


async def update_settings(user_id: int, **values) -> UserSettings:
    """Меняет указанные поля настроек, например update_settings(5, remind_min=15)."""
    await get_settings(user_id)  # гарантируем, что строка есть
    async with Session() as s:
        st = await s.scalar(select(UserSettings).where(UserSettings.user_id == user_id))
        for key, value in values.items():
            setattr(st, key, value)
        await s.commit()
        return st


async def paused_user_ids() -> set[int]:
    async with Session() as s:
        rows = await s.scalars(select(UserSettings.user_id).where(UserSettings.alerts_paused))
        return set(rows)


async def macro_subscribers_full() -> list[tuple[int, UserSettings, list[str]]]:
    """Все подписчики макро: (tg_id, его настройки, монеты из его активных уровней)."""
    coins_by_tg = await macro_subscribers_with_symbols()
    async with Session() as s:
        rows = await s.execute(
            select(User.id, User.tg_id, UserSettings)
            .join(MacroSubscription, MacroSubscription.user_id == User.id)
            .outerjoin(UserSettings, UserSettings.user_id == User.id)
        )
        return [(tg_id, st or default_settings(uid), coins_by_tg.get(tg_id, []))
                for uid, tg_id, st in rows]
