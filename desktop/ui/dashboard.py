"""
Dashboard widget – the home screen of the PrivateNet desktop application.

Displays:
- Connection status card (status indicator, server IP, VPN IP)
- Session duration counter (ticking every second)
- Upload / download statistics
- Mini system-metrics strip (CPU, RAM)
- Refresh button

Data is fetched via async API calls marshalled through QThread.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Optional

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QObject, Slot
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

import structlog

from services.system_monitor import SystemMonitor, format_bytes

log = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Small async-in-thread helper
# ---------------------------------------------------------------------------


class _FetchWorker(QObject):
    """Runs async API calls in a dedicated thread and emits results."""

    vpn_status_ready = Signal(dict)
    traffic_ready = Signal(dict)
    error = Signal(str)
    finished = Signal()

    def __init__(self, base_url: str = "http://localhost:8000") -> None:
        super().__init__()
        self._base_url = base_url

    @Slot()
    def run(self) -> None:
        asyncio.run(self._fetch())
        self.finished.emit()

    async def _fetch(self) -> None:
        from services.api_client import ApiClient, ApiError, ConnectionError as ConnErr

        try:
            async with ApiClient(self._base_url) as client:
                try:
                    status = await client.get_vpn_status()
                    self.vpn_status_ready.emit(status)
                except (ApiError, ConnErr) as exc:
                    self.error.emit(str(exc))
                    return

                try:
                    traffic = await client.get_traffic()
                    self.traffic_ready.emit(traffic)
                except (ApiError, ConnErr):
                    pass  # Traffic stats are non-critical
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))


# ---------------------------------------------------------------------------
# Card widget helper
# ---------------------------------------------------------------------------


class _Card(QFrame):
    """A bordered, rounded card container."""

    def __init__(self, title: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setStyleSheet(
            "#Card { background: #181825; border: 1px solid #313244; border-radius: 10px; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)

        hdr = QLabel(title.upper())
        hdr.setStyleSheet("color: #6c7086; font-size: 10px; font-weight: bold; letter-spacing: 1px;")
        layout.addWidget(hdr)

        self.content_layout = layout


# ---------------------------------------------------------------------------
# Dashboard widget
# ---------------------------------------------------------------------------


class DashboardWidget(QWidget):
    """Main dashboard view."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._connected_since: Optional[float] = None
        self._monitor = SystemMonitor()
        self._fetch_thread: Optional[QThread] = None

        self._build_ui()

        # Tick duration counter every second
        self._duration_timer = QTimer(self)
        self._duration_timer.timeout.connect(self._tick_duration)
        self._duration_timer.start(1000)

        # Refresh metrics every 10 s
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self.refresh)
        self._refresh_timer.start(10_000)

        # Start system monitor
        self._monitor.start_monitoring(self._on_metrics, interval_seconds=5)

        # Initial fetch
        self.refresh()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        # Header row
        hdr_row = QHBoxLayout()
        page_title = QLabel("Dashboard")
        page_title.setProperty("role", "heading")
        page_title.setStyleSheet("font-size: 20px; font-weight: bold; color: #cdd6f4;")
        hdr_row.addWidget(page_title)
        hdr_row.addStretch()

        self._refresh_btn = QPushButton("⟳  Refresh")
        self._refresh_btn.clicked.connect(self.refresh)
        hdr_row.addWidget(self._refresh_btn)
        root.addLayout(hdr_row)

        # Loading label
        self._loading_label = QLabel("Loading…")
        self._loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._loading_label.setStyleSheet("color: #6c7086; font-size: 12px;")
        self._loading_label.hide()
        root.addWidget(self._loading_label)

        # Grid of cards
        grid = QGridLayout()
        grid.setSpacing(16)

        # --- Connection status card ---
        status_card = _Card("Connection Status")
        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet("font-size: 32px; color: #f38ba8;")
        self._status_label = QLabel("Disconnected")
        self._status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #cdd6f4;")

        self._server_ip_label = QLabel("Server: —")
        self._server_ip_label.setStyleSheet("color: #6c7086; font-size: 12px;")
        self._vpn_ip_label = QLabel("VPN IP: —")
        self._vpn_ip_label.setStyleSheet("color: #6c7086; font-size: 12px;")

        status_card.content_layout.addWidget(self._status_dot)
        status_card.content_layout.addWidget(self._status_label)
        status_card.content_layout.addWidget(self._server_ip_label)
        status_card.content_layout.addWidget(self._vpn_ip_label)
        grid.addWidget(status_card, 0, 0)

        # --- Duration card ---
        dur_card = _Card("Session Duration")
        self._duration_label = QLabel("00:00:00")
        self._duration_label.setStyleSheet(
            "font-size: 36px; font-weight: bold; color: #89b4fa; font-family: 'Cascadia Code', 'Consolas', monospace;"
        )
        dur_card.content_layout.addWidget(self._duration_label)
        grid.addWidget(dur_card, 0, 1)

        # --- Traffic card ---
        traffic_card = _Card("Traffic")
        self._upload_label = QLabel("↑ Upload: —")
        self._upload_label.setStyleSheet("font-size: 14px; color: #a6e3a1;")
        self._download_label = QLabel("↓ Download: —")
        self._download_label.setStyleSheet("font-size: 14px; color: #89b4fa;")
        traffic_card.content_layout.addWidget(self._upload_label)
        traffic_card.content_layout.addWidget(self._download_label)
        grid.addWidget(traffic_card, 1, 0)

        # --- System metrics card ---
        metrics_card = _Card("System")
        self._cpu_label = QLabel("CPU: —")
        self._mem_label = QLabel("Memory: —")
        self._net_up_label = QLabel("Net ↑: —")
        self._net_down_label = QLabel("Net ↓: —")
        for lbl in (self._cpu_label, self._mem_label, self._net_up_label, self._net_down_label):
            lbl.setStyleSheet("font-size: 12px; color: #cdd6f4;")
            metrics_card.content_layout.addWidget(lbl)
        grid.addWidget(metrics_card, 1, 1)

        root.addLayout(grid)
        root.addStretch()

    # ------------------------------------------------------------------
    # Refresh / data fetching
    # ------------------------------------------------------------------

    @Slot()
    def refresh(self) -> None:
        """Kick off a background data fetch."""
        if self._fetch_thread and self._fetch_thread.isRunning():
            return  # Already fetching

        self._loading_label.show()
        self._refresh_btn.setEnabled(False)

        self._fetch_thread = QThread()
        worker = _FetchWorker()
        worker.moveToThread(self._fetch_thread)

        worker.vpn_status_ready.connect(self._on_vpn_status)
        worker.traffic_ready.connect(self._on_traffic)
        worker.error.connect(self._on_fetch_error)
        worker.finished.connect(self._fetch_thread.quit)
        worker.finished.connect(self._on_fetch_done)
        self._fetch_thread.started.connect(worker.run)

        # Keep worker alive while thread runs
        worker.moveToThread(self._fetch_thread)
        self._fetch_thread.start()

    @Slot(dict)
    def _on_vpn_status(self, data: dict[str, Any]) -> None:
        connected: bool = data.get("connected", False)
        server_ip: str = data.get("server_ip", "—")
        vpn_ip: str = data.get("vpn_ip", "—")

        if connected:
            self._status_dot.setStyleSheet("font-size: 32px; color: #a6e3a1;")
            self._status_label.setText("Connected")
            self._status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #a6e3a1;")
            if self._connected_since is None:
                self._connected_since = time.monotonic()
        else:
            self._status_dot.setStyleSheet("font-size: 32px; color: #f38ba8;")
            self._status_label.setText("Disconnected")
            self._status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f38ba8;")
            self._connected_since = None
            self._duration_label.setText("00:00:00")

        self._server_ip_label.setText(f"Server: {server_ip}")
        self._vpn_ip_label.setText(f"VPN IP: {vpn_ip}")

    @Slot(dict)
    def _on_traffic(self, data: dict[str, Any]) -> None:
        sent: int = data.get("bytes_sent", 0)
        recv: int = data.get("bytes_recv", 0)
        self._upload_label.setText(f"↑ Upload:   {format_bytes(sent)}")
        self._download_label.setText(f"↓ Download: {format_bytes(recv)}")

    @Slot(str)
    def _on_fetch_error(self, error: str) -> None:
        log.warning("dashboard_fetch_error", error=error)

    @Slot()
    def _on_fetch_done(self) -> None:
        self._loading_label.hide()
        self._refresh_btn.setEnabled(True)

    # ------------------------------------------------------------------
    # Periodic updates
    # ------------------------------------------------------------------

    @Slot()
    def _tick_duration(self) -> None:
        if self._connected_since is None:
            return
        elapsed = int(time.monotonic() - self._connected_since)
        hours, rem = divmod(elapsed, 3600)
        minutes, seconds = divmod(rem, 60)
        self._duration_label.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")

    @Slot(dict)
    def _on_metrics(self, data: dict[str, Any]) -> None:
        cpu: float = data.get("cpu_percent", 0.0)
        mem: dict[str, Any] = data.get("memory", {})
        net: dict[str, Any] = data.get("network", {})

        self._cpu_label.setText(f"CPU: {cpu:.1f}%")
        self._mem_label.setText(
            f"Memory: {format_bytes(mem.get('used', 0))} / {format_bytes(mem.get('total', 0))}"
        )
        self._net_up_label.setText(f"Net ↑: {format_bytes(int(net.get('bytes_sent_rate', 0)))}/s")
        self._net_down_label.setText(f"Net ↓: {format_bytes(int(net.get('bytes_recv_rate', 0)))}/s")

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def closeEvent(self, event: Any) -> None:  # type: ignore[override]
        self._duration_timer.stop()
        self._refresh_timer.stop()
        self._monitor.stop_monitoring()
        super().closeEvent(event)
