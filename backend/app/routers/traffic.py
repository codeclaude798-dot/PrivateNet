"""
Traffic statistics router for PrivateNet.
"""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.authentication import get_current_active_user
from app.database import get_db
from app.models import SystemMetric, User
from app.schemas import ApiResponse, TrafficStats
from app.services.monitoring import monitoring_service
from app.services.wireguard import wireguard_service

router = APIRouter(prefix="/traffic", tags=["traffic"])


@router.get("", response_model=ApiResponse[TrafficStats])
async def get_traffic_stats(
    _current_user: User = Depends(get_current_active_user),
) -> ApiResponse[TrafficStats]:
    """
    Return aggregate traffic statistics.

    Combines psutil net I/O counters with the live WireGuard peer count.
    """
    stats = monitoring_service.collect_traffic_stats()
    peers = await wireguard_service.get_peers()
    active = sum(1 for p in peers if p.is_connected)
    # Inject accurate active peer count
    stats = TrafficStats(
        total_bytes_sent=stats.total_bytes_sent,
        total_bytes_received=stats.total_bytes_received,
        active_peers=active,
        timestamp=stats.timestamp,
    )
    return ApiResponse(success=True, data=stats)


@router.get("/history", response_model=ApiResponse[List[dict]])
async def get_traffic_history(
    metric: str = Query(
        default="cpu_percent",
        description="Metric name to retrieve (e.g. cpu_percent, memory_percent).",
    ),
    limit: int = Query(default=50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_active_user),
) -> ApiResponse[List[dict]]:
    """
    Return the last N recorded data points for a named system metric.

    Available metric names: ``cpu_percent``, ``memory_percent``,
    ``disk_percent``.
    """
    rows: List[SystemMetric] = await monitoring_service.get_metric_history(
        db, metric, limit
    )
    history = [
        {
            "timestamp": row.recorded_at.isoformat(),
            "value": row.metric_value,
            "unit": row.unit,
        }
        for row in rows
    ]
    return ApiResponse(success=True, data=history)
