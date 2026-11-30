"""
PrivateNet FastAPI application entry point.

Startup sequence:
  1. Initialise structured logging.
  2. Create DB tables (via lifespan).
  3. Bootstrap a default admin user if the users table is empty.
  4. Start background metric collection.
  5. Mount all API routers.
  6. Register middleware: CORS, rate limiting, global exception handlers.
"""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.limiter import limiter

from app.authentication import hash_password, router as auth_router
from app.config import settings
from app.database import AsyncSessionLocal, create_tables, engine
from app.models import User
from app.routers.devices import router as devices_router
from app.routers.health import router as health_router
from app.routers.status import router as status_router
from app.routers.traffic import router as traffic_router
from app.services.monitoring import monitoring_service

# ── Structured logging ────────────────────────────────────────────────────────

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer() if settings.DEV_MODE
        else structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        __import__("logging").getLevelName(settings.LOG_LEVEL)
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

log = structlog.get_logger(__name__)

# ── Rate limiter configured in app.limiter ───────────────────────────────────

# ── Bootstrap helpers ─────────────────────────────────────────────────────────

_APP_START = time.monotonic()


async def _bootstrap_admin() -> None:
    """Create a default admin user if no users exist in the database."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(func.count()).select_from(User))
        count: int = result.scalar_one()
        if count == 0:
            password = settings.ADMIN_PASSWORD
            if password == "changeme":
                log.warning(
                    "bootstrap.default_password_in_use",
                    advice="Set ADMIN_PASSWORD env var before going to production.",
                )
            admin = User(
                username="admin",
                hashed_password=hash_password(password),
                is_active=True,
                is_admin=True,
            )
            session.add(admin)
            await session.commit()
            log.info("bootstrap.admin_user_created", username="admin")
        else:
            log.debug("bootstrap.admin_exists", user_count=count)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup → yield → shutdown."""
    log.info(
        "privatenet.starting",
        version=settings.VERSION,
        dev_mode=settings.DEV_MODE,
        db_url=settings.DATABASE_URL,
    )
    if settings.DEV_MODE:
        log.warning(
            "privatenet.dev_mode_active",
            advice="DEV_MODE is ON. Set DEV_MODE=false in production.",
        )

    await create_tables()
    await _bootstrap_admin()
    monitoring_service.start_background_collection()

    yield  # ← application runs here

    monitoring_service.stop_background_collection()
    await engine.dispose()
    log.info("privatenet.shutdown")


# ── Application factory ───────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.VERSION,
        description=(
            "**PrivateNet** – WireGuard VPN management API.\n\n"
            "Manage devices, monitor traffic, and control your private network "
            "through a RESTful interface.\n\n"
            "> ⚠️ **DEV MODE ACTIVE** – mock WireGuard data is returned."
            if settings.DEV_MODE
            else "**PrivateNet** – WireGuard VPN management API."
        ),
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        lifespan=lifespan,
    )

    # ── Rate limiting ──────────────────────────────────────────────────────
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # ── CORS ───────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Request-ID middleware ──────────────────────────────────────────────
    @app.middleware("http")
    async def add_request_id(request: Request, call_next: Any) -> Any:
        request_id = str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    # ── Global exception handlers ──────────────────────────────────────────
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        log.warning(
            "request.validation_error",
            path=request.url.path,
            errors=exc.errors(),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "message": "Validation error",
                "errors": [
                    f"{'.'.join(str(loc) for loc in e['loc'])}: {e['msg']}"
                    for e in exc.errors()
                ],
            },
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        log.error(
            "request.unhandled_exception",
            path=request.url.path,
            error=str(exc),
            exc_info=exc,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "message": "An internal server error occurred.",
            },
        )

    # ── Routers ────────────────────────────────────────────────────────────
    app.include_router(health_router, prefix="/api")
    app.include_router(status_router, prefix="/api")
    app.include_router(auth_router)
    app.include_router(devices_router, prefix="/api")
    app.include_router(traffic_router, prefix="/api")

    return app


app = create_app()
