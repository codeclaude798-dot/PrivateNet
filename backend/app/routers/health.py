"""
Health check router for PrivateNet.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter

from app.config import settings
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])

_START_TIME = time.monotonic()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Returns a lightweight liveness / readiness probe response.

    Suitable for load balancers and container orchestration health checks.
    """
    return HealthResponse(
        status="ok",
        version=settings.VERSION,
        timestamp=datetime.now(timezone.utc),
        uptime_seconds=round(time.monotonic() - _START_TIME, 2),
    )
