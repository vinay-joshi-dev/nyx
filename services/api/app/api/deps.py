"""FastAPI authentication and ownership dependencies."""

import uuid

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthenticationError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repo import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    token_query: str | None = Query(default=None, alias="token"),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Authenticate user via Bearer JWT (or query token for browser EventSource SSE)."""
    raw_token = credentials.credentials if credentials else token_query
    if not raw_token:
        raise AuthenticationError("Authentication credentials were not provided")

    payload = decode_token(raw_token, expected_type="access")
    user_id = uuid.UUID(str(payload["sub"]))
    user = await UserRepository(db).get_by_id(user_id)
    if not user or not user.is_active:
        raise AuthenticationError("User account is inactive or missing")
    return user


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """Optionally authenticate a user (used for controlled share-token report access)."""
    if not credentials:
        return None
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = uuid.UUID(str(payload["sub"]))
        user = await UserRepository(db).get_by_id(user_id)
        return user if user and user.is_active else None
    except Exception:
        return None
