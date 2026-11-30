"""
System monitoring service for PrivateNet.

Collects CPU, memory, disk, and network metrics using psutil and persists
snapshots to the database via periodic background tasks.
"""
from __future__ import annotations

import asyncio
import platform
import time
from datetime import datetime, timezone
from typing import List

import psutil
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SystemMetric
from app.schemas import SystemInfo, TrafficStats

log = structlog.get_logger(__name__)

# Track process start time for uptime calculation
_PROCESS_START = time.monotonic()


class MonitoringService:
    """Collects and stores system health metrics."""

    def __init__(self, collection_interval: int = 60) -> None:
        self._interval = collection_interval
        self._task: asyncio.Task | None = None

    # ── System metrics ─────────────────────────────────────────────────────

    def collect_system_metrics(self) -> SystemInfo:
        """Return a SystemInfo snapshot using psutil."""
        cpu = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        uptime = time.monotonic() - _PROCESS_START

        # load_average is not available on Windows; use a zero tuple there.
        try:
            load_avg = list(psutil.getloadavg())
        except AttributeError:
            load_avg = [0.0, 0.0, 0.0]

        return SystemInfo(
            cpu_percent=round(cpu, 2),
            memory_percent=round(mem.percent, 2),
            disk_percent=round(disk.percent, 2),
            uptime_seconds=round(uptime, 2),
            load_average=[round(x, 2) for x in load_avg],
        )

    # ── Traffic stats ──────────────────────────────────────────────────────

    def collect_traffic_stats(self) -> TrafficStats:
        """
        Return aggregate network I/O statistics.

        Uses psutil net_io_counters as a proxy when WireGuard-specific
        counters are unavailable.
        """
        counters = psutil.net_io_counters()
        return TrafficStats(
            total_bytes_sent=counters.bytes_sent if counters else 0,
            total_bytes_received=counters.bytes_recv if counters else 0,
            active_peers=0,  # updated by callers who have WG context
            timestamp=datetime.now(timezone.utc),
        )

    # ── Database persistence ───────────────────────────────────────────────

    async def record_metric_to_db(
        self,
        session: AsyncSession,
        name: str,
        value: float,
        unit: str,
    ) -> None:
        """Persist a single metric snapshot to the database."""
        metric = SystemMetric(
            metric_name=name,
            metric_value=value,
            unit=unit,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(metric)
        # Commit is handled by the caller (get_db dependency) or background task.

    async def get_metric_history(
        self,
        session: AsyncSession,
        name: str,
        limit: int = 100,
    ) -> List[SystemMetric]:
        """Return the most recent *limit* records for a named metric."""
        result = await session.execute(
            select(SystemMetric)
            .where(SystemMetric.metric_name == name)
            .order_by(SystemMetric.recorded_at.desc())
            .limit(limit)
        )
        rows = result.scalars().all()
        return list(reversed(rows))  # oldest → newest

    # ── Background collection ──────────────────────────────────────────────

    async def _collection_loop(self) -> None:
        """Persist system metrics on a fixed interval."""
        from app.database import AsyncSessionLocal  # avoid circular import at module level

        log.info("monitoring.background_collection.started", interval=self._interval)
        while True:
            try:
                await asyncio.sleep(self._interval)
                info = self.collect_system_metrics()
                async with AsyncSessionLocal() as session:
                    await self.record_metric_to_db(session, "cpu_percent", info.cpu_percent, "%")
                    await self.record_metric_to_db(session, "memory_percent", info.memory_percent, "%")
                    await self.record_metric_to_db(session, "disk_percent", info.disk_percent, "%")
                    await session.commit()
                log.debug("monitoring.metrics_recorded")
            except asyncio.CancelledError:
                log.info("monitoring.background_collection.stopped")
                break
            except Exception as exc:  # noqa: BLE001
                log.error("monitoring.collection_error", error=str(exc))

    def start_background_collection(self) -> None:
        """Schedule the metric collection loop as an asyncio background task."""
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(
                self._collection_loop(), name="metric-collector"
            )
            log.info("monitoring.background_task_scheduled")

    def stop_background_collection(self) -> None:
        """Cancel the background collection task if running."""
        if self._task and not self._task.done():
            self._task.cancel()


# Module-level singleton
monitoring_service = MonitoringService()
