"""FastAPI application entrypoint with security headers, CORS, rate limiting, and in-process worker fallback."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.api.routes import auth, reports, research, settings, sources
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.session import engine
from app.services.event_bus import broker
from app.services.rate_limit import RateLimitMiddleware
from app.workers.runner import worker_loop


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach hardened HTTP security headers to all API responses."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    configure_logging()

    if cfg.app_env == "development":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            # Ensure new columns are present on existing local SQLite dev databases
            if cfg.database_url.startswith("sqlite"):
                migrations = [
                    ("user_settings", "default_report_language", "VARCHAR(8) NOT NULL DEFAULT 'en'"),
                    ("research_sessions", "report_language", "VARCHAR(8) NOT NULL DEFAULT 'en'"),
                    ("research_reports", "language", "VARCHAR(8) NOT NULL DEFAULT 'en'"),
                    ("research_reports", "translated_versions", "JSON NOT NULL DEFAULT '{}'"),
                ]
                for table, col, ddl in migrations:
                    cols = {
                        row[1]
                        for row in (await conn.execute(text(f"PRAGMA table_info({table})"))).fetchall()
                    }
                    if col not in cols:
                        await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))

    stop_event = asyncio.Event()
    local_worker_task: asyncio.Task | None = None
    if cfg.app_env != "test":
        redis_conn = await broker._get_redis()
        if redis_conn is None:
            local_worker_task = asyncio.create_task(worker_loop(stop_event))

    try:
        yield
    finally:
        stop_event.set()
        if local_worker_task is not None:
            local_worker_task.cancel()
            try:
                await local_worker_task
            except asyncio.CancelledError:
                pass


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="Nyx Autonomous Research API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        requests_per_minute=cfg.rate_limit_requests_per_minute,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Last-Event-ID"],
    )

    register_exception_handlers(app)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "nyx-api"}

    app.include_router(auth.router)
    app.include_router(research.router)
    app.include_router(reports.router)
    app.include_router(sources.router)
    app.include_router(settings.router)
    return app


app = create_app()
