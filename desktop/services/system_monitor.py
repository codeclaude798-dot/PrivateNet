"""
System resource monitor for PrivateNet desktop.

Collects CPU, memory, disk, and network statistics and delivers them to the
UI via a Qt-compatible worker thread.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, Optional

import psutil  # type: ignore[import-untyped]
import structlog
from PySide6.QtCore import QThread, Signal, QObject

log = structlog.get_logger(__name__)


def _safe_psutil(fn: Callable[[], Any], default: Any = None) -> Any:
    """Call a psutil function, returning *default* on any exception."""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        log.debug("psutil_error", error=str(exc))
        return default


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def format_bytes(num_bytes: int) -> str:
    """Convert a byte count to a human-readable string (IEC prefixes)."""
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024.0  # type: ignore[assignment]
    return f"{num_bytes:.1f} PiB"


# ---------------------------------------------------------------------------
# Metric collection
# ---------------------------------------------------------------------------


class SystemMonitor:
    """
    Collects system metrics and optionally streams them on a background QThread.

    Example::

        monitor = SystemMonitor()
        metrics = monitor.collect_metrics()

        def on_metrics(data):
            print(data)

        monitor.start_monitoring(on_metrics, interval_seconds=5)
        # … later …
        monitor.stop_monitoring()
    """

    def __init__(self) -> None:
        self._worker: Optional[_MonitorWorker] = None
        self._thread: Optional[QThread] = None
        # Baseline snapshot for delta calculations
        self._prev_net: Optional[Any] = None
        self._prev_time: float = 0.0

    # ------------------------------------------------------------------
    # One-shot metric collection
    # ------------------------------------------------------------------

    def get_network_stats(self) -> dict[str, Any]:
        """
        Return cumulative and per-interval network statistics.

        Keys: ``bytes_sent``, ``bytes_recv``, ``packets_sent``, ``packets_recv``,
        ``bytes_sent_rate``, ``bytes_recv_rate`` (bytes/s since last call).
        """
        counters = _safe_psutil(psutil.net_io_counters, None)
        now = time.monotonic()

        result: dict[str, Any] = {
            "bytes_sent": 0,
            "bytes_recv": 0,
            "packets_sent": 0,
            "packets_recv": 0,
            "bytes_sent_rate": 0.0,
            "bytes_recv_rate": 0.0,
        }

        if counters is None:
            return result

        result["bytes_sent"] = counters.bytes_sent
        result["bytes_recv"] = counters.bytes_recv
        result["packets_sent"] = counters.packets_sent
        result["packets_recv"] = counters.packets_recv

        if self._prev_net is not None:
            elapsed = now - self._prev_time
            if elapsed > 0:
                result["bytes_sent_rate"] = (counters.bytes_sent - self._prev_net.bytes_sent) / elapsed
                result["bytes_recv_rate"] = (counters.bytes_recv - self._prev_net.bytes_recv) / elapsed

        self._prev_net = counters
        self._prev_time = now
        return result

    def collect_metrics(self) -> dict[str, Any]:
        """
        Return a snapshot of key system metrics.

        Returns::

            {
              "cpu_percent": float,
              "memory": {"total": int, "used": int, "percent": float},
              "disk": {"total": int, "used": int, "percent": float},
              "network": { … get_network_stats() … },
              "timestamp": float,
            }
        """
        mem = _safe_psutil(psutil.virtual_memory, None)
        disk = _safe_psutil(lambda: psutil.disk_usage("/"), None)

        return {
            "cpu_percent": _safe_psutil(lambda: psutil.cpu_percent(interval=None), 0.0),
            "memory": {
                "total": mem.total if mem else 0,
                "used": mem.used if mem else 0,
                "percent": mem.percent if mem else 0.0,
            },
            "disk": {
                "total": disk.total if disk else 0,
                "used": disk.used if disk else 0,
                "percent": disk.percent if disk else 0.0,
            },
            "network": self.get_network_stats(),
            "timestamp": time.time(),
        }

    # ------------------------------------------------------------------
    # Background monitoring
    # ------------------------------------------------------------------

    def start_monitoring(
        self,
        callback: Callable[[dict[str, Any]], None],
        interval_seconds: float = 5.0,
    ) -> None:
        """
        Start a background QThread that calls *callback* with fresh metrics
        every *interval_seconds* seconds.

        Calling this while already monitoring replaces the old worker.
        """
        self.stop_monitoring()

        self._thread = QThread()
        self._worker = _MonitorWorker(self, interval_seconds)
        self._worker.moveToThread(self._thread)
        self._worker.metrics_ready.connect(callback)
        self._thread.started.connect(self._worker.run)
        self._thread.start()
        log.info("monitoring_started", interval=interval_seconds)

    def stop_monitoring(self) -> None:
        """Stop the background monitoring thread (if running)."""
        if self._worker:
            self._worker.stop()
        if self._thread:
            self._thread.quit()
            self._thread.wait(3000)
        self._worker = None
        self._thread = None
        log.info("monitoring_stopped")


# ---------------------------------------------------------------------------
# Qt worker
# ---------------------------------------------------------------------------


class _MonitorWorker(QObject):
    """QObject that lives on a QThread and emits collected metrics."""

    metrics_ready: Signal = Signal(dict)

    def __init__(self, monitor: SystemMonitor, interval: float) -> None:
        super().__init__()
        self._monitor = monitor
        self._interval = interval
        self._running = threading.Event()
        self._running.set()

    def run(self) -> None:
        while self._running.is_set():
            try:
                data = self._monitor.collect_metrics()
                self.metrics_ready.emit(data)
            except Exception as exc:  # noqa: BLE001
                log.warning("monitor_error", error=str(exc))
            # Sleep in short increments so stop() is responsive
            deadline = time.monotonic() + self._interval
            while self._running.is_set() and time.monotonic() < deadline:
                time.sleep(0.1)

    def stop(self) -> None:
        self._running.clear()
