"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the Nyx API and worker services."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Nyx"
    app_env: Literal["development", "test", "production"] = "development"
    app_debug: bool = False

    # Security & JWT
    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-change-in-production-64-chars-minimum",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    app_encryption_key: str = "dev-encryption-passphrase-change-me"

    # Networking & Rate Limiting
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    rate_limit_requests_per_minute: int = 120

    # Database
    database_url: str = "postgresql+asyncpg://nyx:nyx_dev_password@localhost:5432/nyx"
    sync_database_url: str = "postgresql://nyx:nyx_dev_password@localhost:5432/nyx"

    # Redis & Worker
    redis_url: str = "redis://localhost:6379/0"
    use_in_memory_broker: bool = False

    # Search
    tavily_api_key: str = ""
    search_timeout_seconds: int = 20

    # LLM Providers
    default_llm_provider: str = "google_gemini"
    google_api_key: str = ""
    openai_api_key: str = ""
    groq_api_key: str = ""
    openai_compatible_base_url: str = ""
    openai_compatible_api_key: str = ""

    # Stage Model Defaults
    planning_model: str = "gemini-3.5-flash-lite"
    query_model: str = "gemini-3.5-flash-lite"
    extraction_model: str = "gemini-3.5-flash-lite"
    verification_model: str = "gemini-3.5-flash-lite"
    synthesis_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "text-embedding-3-small"

    # LangSmith
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "nyx-research"

    # HTTP extraction
    http_fetch_timeout_seconds: int = 12
    max_extracted_chars: int = 24000


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
