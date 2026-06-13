from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email.lower()))


async def get_user_by_id(db: AsyncSession, user_id: str) -> User | None:
    return await db.get(User, user_id)


async def register_user(db: AsyncSession, email: str, password: str, full_name: str | None = None) -> User:
    user = User(email=email.lower(), password_hash=hash_password(password), full_name=full_name)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(db, email)
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


async def create_token_pair(db: AsyncSession, user: User) -> tuple[str, str]:
    settings = get_settings()
    refresh_token = generate_refresh_token()
    token_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(token_row)
    await db.commit()
    return create_access_token(user.id), refresh_token


async def refresh_token_pair(db: AsyncSession, refresh_token: str) -> tuple[str, str] | None:
    token_hash = hash_refresh_token(refresh_token)
    token_row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if token_row is None or token_row.revoked_at is not None:
        return None
    expires_at = token_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        return None
    user = await db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        return None

    token_row.revoked_at = now
    access_token, new_refresh_token = await create_token_pair(db, user)
    await db.commit()
    return access_token, new_refresh_token


async def revoke_refresh_token(db: AsyncSession, refresh_token: str) -> bool:
    token_hash = hash_refresh_token(refresh_token)
    token_row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if token_row is None or token_row.revoked_at is not None:
        return False
    token_row.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    return True
