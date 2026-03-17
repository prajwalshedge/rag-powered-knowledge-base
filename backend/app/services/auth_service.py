from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.user import User, RefreshToken
from app.core.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token,
    decode_token
)
from app.core.exceptions import CredentialsException, ConflictException
from app.core.config import get_settings
import hashlib
import uuid

settings = get_settings()


class AuthService:

    @staticmethod
    async def register(db: AsyncSession, email: str, password: str, full_name: str | None) -> User:
        existing = await db.scalar(select(User).where(User.email == email))
        if existing:
            raise ConflictException

        user = User(email=email, password_hash=hash_password(password), full_name=full_name)
        db.add(user)
        await db.flush()  # get user.id before commit
        return user

    @staticmethod
    async def login(db: AsyncSession, email: str, password: str) -> dict:
        user = await db.scalar(select(User).where(User.email == email))
        if not user or not verify_password(password, user.password_hash):
            raise CredentialsException

        access_token = create_access_token(str(user.id))
        refresh_token = create_refresh_token(str(user.id))

        # Store hashed refresh token for revocation checks
        token_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        db.add(RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at))

        return {"access_token": access_token, "refresh_token": refresh_token}

    @staticmethod
    async def refresh(db: AsyncSession, refresh_token: str) -> dict:
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise CredentialsException

        token_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
        stored = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        if not stored or stored.revoked or stored.expires_at < datetime.now(timezone.utc):
            raise CredentialsException

        new_access = create_access_token(payload["sub"])
        return {"access_token": new_access, "refresh_token": refresh_token}

    @staticmethod
    async def logout(db: AsyncSession, refresh_token: str) -> None:
        token_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
        stored = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        if stored:
            stored.revoked = True
