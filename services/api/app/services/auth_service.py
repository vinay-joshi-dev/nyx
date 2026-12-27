"""Authentication service with Argon2 verification, JWT issuance, and refresh token rotation."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User, Workspace
from app.repositories.user_repo import UserRepository
from app.schemas.auth import AuthMeResponse, TokenResponse, UserOut, WorkspaceOut


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = UserRepository(db)

    async def register(self, email: str, full_name: str, password: str) -> TokenResponse:
        existing = await self.repo.get_by_email(email)
        if existing:
            raise ConflictError("An account with this email already exists")

        pw_hash = hash_password(password)
        user, workspace, _ = await self.repo.create_user_with_workspace(
            email=email,
            full_name=full_name,
            password_hash=pw_hash,
        )
        return self._build_token_response(user, workspace)

    async def login(self, email: str, password: str) -> TokenResponse:
        user = await self.repo.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid email or password")
        if not user.is_active:
            raise AuthenticationError("Account is disabled")

        workspace = await self.repo.get_primary_workspace(user.id)
        return self._build_token_response(user, workspace)

    async def refresh(self, refresh_token: str) -> TokenResponse:
        payload = decode_token(refresh_token, expected_type="refresh")
        jti = str(payload.get("jti", ""))
        user_id = uuid.UUID(str(payload["sub"]))

        if await self.repo.is_token_revoked(jti):
            raise AuthenticationError("Refresh token has been revoked")

        user = await self.repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise AuthenticationError("User not found or inactive")

        exp_ts = int(payload.get("exp", 0))
        await self.repo.revoke_token(
            jti=jti,
            user_id=user.id,
            expires_at=datetime.fromtimestamp(exp_ts, tz=UTC),
        )
        workspace = await self.repo.get_primary_workspace(user.id)
        return self._build_token_response(user, workspace)

    async def logout(self, refresh_token: str | None, current_user: User) -> None:
        if not refresh_token:
            return
        payload = decode_token(refresh_token, expected_type="refresh")
        jti = str(payload.get("jti", ""))
        if jti:
            exp_ts = int(payload.get("exp", 0))
            await self.repo.revoke_token(
                jti=jti,
                user_id=current_user.id,
                expires_at=datetime.fromtimestamp(exp_ts, tz=UTC),
            )

    async def get_me(self, user: User) -> AuthMeResponse:
        workspace = await self.repo.get_primary_workspace(user.id)
        return AuthMeResponse(
            user=UserOut.model_validate(user),
            workspace=WorkspaceOut.model_validate(workspace) if workspace else None,
        )

    @staticmethod
    def _build_token_response(user: User, workspace: Workspace | None) -> TokenResponse:
        access_token, _ = create_access_token(str(user.id), user.email)
        refresh_token, _ = create_refresh_token(str(user.id))
        return TokenResponse(
            user=UserOut.model_validate(user),
            workspace=WorkspaceOut.model_validate(workspace) if workspace else None,
            access_token=access_token,
            refresh_token=refresh_token,
        )
