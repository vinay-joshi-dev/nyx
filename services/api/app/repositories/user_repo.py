"""User, workspace, settings, API key, and token revocation repository."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.user import APIKeyReference, RevokedToken, User, UserSettings, Workspace


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower().strip())
        return await self.db.scalar(stmt)

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(User.id == user_id)
        return await self.db.scalar(stmt)

    async def create_user_with_workspace(
        self, email: str, full_name: str, password_hash: str
    ) -> tuple[User, Workspace, UserSettings]:
        settings_cfg = get_settings()
        user = User(
            email=email.lower().strip(),
            full_name=full_name.strip(),
            password_hash=password_hash,
        )
        self.db.add(user)
        await self.db.flush()

        slug_base = email.split("@")[0].lower().replace(".", "-").replace("_", "-")
        workspace = Workspace(
            owner_id=user.id,
            name=f"{full_name.strip().split()[0]}'s Research Desk",
            slug=f"{slug_base}-{str(user.id)[:8]}",
            description="Primary autonomous research workspace",
        )
        user_settings = UserSettings(
            user_id=user.id,
            default_provider=settings_cfg.default_llm_provider,
            planning_model=settings_cfg.planning_model,
            query_model=settings_cfg.query_model,
            extraction_model=settings_cfg.extraction_model,
            verification_model=settings_cfg.verification_model,
            synthesis_model=settings_cfg.synthesis_model,
        )
        self.db.add(workspace)
        self.db.add(user_settings)
        await self.db.flush()
        return user, workspace, user_settings

    async def get_primary_workspace(self, user_id: uuid.UUID) -> Workspace | None:
        stmt = select(Workspace).where(Workspace.owner_id == user_id).order_by(Workspace.created_at.asc())
        return await self.db.scalar(stmt)

    async def get_settings(self, user_id: uuid.UUID) -> UserSettings | None:
        stmt = select(UserSettings).where(UserSettings.user_id == user_id)
        return await self.db.scalar(stmt)

    async def list_api_keys(self, user_id: uuid.UUID) -> list[APIKeyReference]:
        stmt = (
            select(APIKeyReference)
            .where(APIKeyReference.user_id == user_id)
            .order_by(APIKeyReference.provider.asc(), APIKeyReference.created_at.desc())
        )
        result = await self.db.scalars(stmt)
        return list(result.all())

    async def get_api_key(self, user_id: uuid.UUID, key_id: uuid.UUID) -> APIKeyReference | None:
        stmt = select(APIKeyReference).where(
            APIKeyReference.id == key_id,
            APIKeyReference.user_id == user_id,
        )
        return await self.db.scalar(stmt)

    async def get_active_key_for_provider(
        self, user_id: uuid.UUID, provider: str
    ) -> APIKeyReference | None:
        stmt = (
            select(APIKeyReference)
            .where(
                APIKeyReference.user_id == user_id,
                APIKeyReference.provider == provider,
                APIKeyReference.is_active.is_(True),
            )
            .order_by(APIKeyReference.updated_at.desc())
        )
        return await self.db.scalar(stmt)

    async def upsert_api_key(
        self,
        user_id: uuid.UUID,
        provider: str,
        label: str,
        encrypted_key: str,
        key_fingerprint: str,
    ) -> APIKeyReference:
        stmt = select(APIKeyReference).where(
            APIKeyReference.user_id == user_id,
            APIKeyReference.provider == provider,
            APIKeyReference.label == label,
        )
        existing = await self.db.scalar(stmt)
        if existing:
            existing.encrypted_key = encrypted_key
            existing.key_fingerprint = key_fingerprint
            existing.is_active = True
            await self.db.flush()
            return existing

        ref = APIKeyReference(
            user_id=user_id,
            provider=provider,
            label=label,
            encrypted_key=encrypted_key,
            key_fingerprint=key_fingerprint,
            is_active=True,
        )
        self.db.add(ref)
        await self.db.flush()
        return ref

    async def revoke_token(self, jti: str, user_id: uuid.UUID, expires_at: datetime) -> None:
        existing = await self.db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
        if not existing:
            self.db.add(
                RevokedToken(
                    jti=jti,
                    user_id=user_id,
                    expires_at=expires_at,
                    revoked_at=datetime.now(UTC),
                )
            )
            await self.db.flush()

    async def is_token_revoked(self, jti: str) -> bool:
        existing = await self.db.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti))
        return existing is not None
