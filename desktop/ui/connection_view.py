"""
Connection view – manage the VPN tunnel state.

Features:
- Animated connect / disconnect button
- Connection state machine (Disconnected / Connecting / Connected / Error)
- Server endpoint and VPN subnet display
- Scrolling connection log (last 20 lines)
- Import config button (file picker)
- All VPN operations run in QThread
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import Qt, QSettings, QThread, Signal, QObject, Slot
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import structlog

log = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Connection states
# ---------------------------------------------------------------------------

DISCONNECTED = "Disconnected"
CONNECTING = "Connecting…"
CONNECTED = "Connected"
DISCONNECTING = "Disconnecting…"
ERROR = "Error"

_STATE_COLORS = {
    DISCONNECTED: "#f38ba8",
    CONNECTING: "#f9e2af",
    CONNECTED: "#a6e3a1",
    DISCONNECTING: "#f9e2af",
    ERROR: "#f38ba8",
}


# ---------------------------------------------------------------------------
# VPN worker
# ---------------------------------------------------------------------------


class _VpnWorker(QObject):
    """Runs VPN operations off the UI thread."""

    success = Signal(str)  # payload: description of what was done
    error = Signal(str)
    finished = Signal()

    def __init__(
        self,
        action: str,
        tunnel_name: str,
        config_path: Optional[str] = None,
    ) -> None:
        super().__init__()
        self._action = action  # "connect" | "disconnect" | "import"
        self._tunnel = tunnel_name
        self._config = config_path

    @Slot()
    def run(self) -> None:
        from services.vpn_manager import VpnManager, VpnError

        mgr = VpnManager()
        try:
            if self._action == "connect":
                mgr.connect_tunnel(self._tunnel)
                self.success.emit(f"Connected to tunnel '{self._tunnel}'")

            elif self._action == "disconnect":
                mgr.disconnect_tunnel(self._tunnel)
                self.success.emit(f"Disconnected from tunnel '{self._tunnel}'")

            elif self._action == "import":
                if not self._config:
                    self.error.emit("No config file specified")
                    return
                mgr.import_tunnel(self._config)
                self.success.emit(f"Imported tunnel from {self._config}")

        except VpnError as exc:
            self.error.emit(str(exc))
        except Exception as exc:  # noqa: BLE001
            self.error.emit(f"Unexpected error: {exc}")
        finally:
            self.finished.emit()


# ---------------------------------------------------------------------------
# Connection view
# ---------------------------------------------------------------------------


class ConnectionView(QWidget):
    """VPN connection management page."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._settings = QSettings("PrivateNet", "Desktop")
        self._state = DISCONNECTED
        self._thread: Optional[QThread] = None
        self._log_lines: list[str] = []

        self._build_ui()
        self._update_state(DISCONNECTED)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 32, 32, 32)
        root.setSpacing(20)

        # Page title
        title = QLabel("VPN Connection")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #cdd6f4;")
        root.addWidget(title)

        # State label
        self._state_label = QLabel(DISCONNECTED)
        self._state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._state_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        root.addWidget(self._state_label)

        # Main connect button
        self._connect_btn = QPushButton("Connect")
        self._connect_btn.setProperty("role", "primary")
        self._connect_btn.setFixedHeight(56)
        self._connect_btn.setStyleSheet(
            "font-size: 18px; font-weight: bold; border-radius: 12px;"
        )
        self._connect_btn.clicked.connect(self._on_connect_clicked)
        root.addWidget(self._connect_btn)

        # Error label
        self._error_label = QLabel("")
        self._error_label.setStyleSheet("color: #f38ba8; font-size: 12px;")
        self._error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._error_label.setWordWrap(True)
        self._error_label.hide()
        root.addWidget(self._error_label)

        # Server info group
        info_group = QGroupBox("Tunnel Information")
        info_layout = QVBoxLayout(info_group)

        tunnel_name: str = self._settings.value("vpn/tunnel_name", "privatenet")  # type: ignore[assignment]
        endpoint: str = self._settings.value("vpn/endpoint", "")  # type: ignore[assignment]
        subnet: str = self._settings.value("vpn/subnet", "")  # type: ignore[assignment]

        self._tunnel_label = QLabel(f"Tunnel name:  {tunnel_name}")
        self._endpoint_label = QLabel(f"Endpoint:         {endpoint or '—'}")
        self._subnet_label = QLabel(f"VPN Subnet:   {subnet or '—'}")
        for lbl in (self._tunnel_label, self._endpoint_label, self._subnet_label):
            lbl.setStyleSheet("font-size: 12px; color: #cdd6f4;")
            info_layout.addWidget(lbl)

        root.addWidget(info_group)

        # Import config button
        import_row = QHBoxLayout()
        self._import_btn = QPushButton("📂  Import WireGuard Config…")
        self._import_btn.clicked.connect(self._on_import)
        import_row.addWidget(self._import_btn)
        import_row.addStretch()
        root.addLayout(import_row)

        # Log area
        log_group = QGroupBox("Connection Log")
        log_layout = QVBoxLayout(log_group)
        self._log_view = QTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setFixedHeight(160)
        log_layout.addWidget(self._log_view)
        root.addWidget(log_group)

        root.addStretch()

    # ------------------------------------------------------------------
    # State machine
    # ------------------------------------------------------------------

    def _update_state(self, state: str, error: str = "") -> None:
        self._state = state
        color = _STATE_COLORS.get(state, "#cdd6f4")
        self._state_label.setText(state)
        self._state_label.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color};")

        in_transition = state in (CONNECTING, DISCONNECTING)
        self._connect_btn.setEnabled(not in_transition)

        if state == CONNECTED:
            self._connect_btn.setText("Disconnect")
            self._connect_btn.setProperty("role", "danger")
        else:
            self._connect_btn.setText("Connect")
            self._connect_btn.setProperty("role", "primary")

        # Force stylesheet re-evaluation
        self._connect_btn.style().unpolish(self._connect_btn)
        self._connect_btn.style().polish(self._connect_btn)

        if error:
            self._error_label.setText(f"⚠  {error}")
            self._error_label.show()
        else:
            self._error_label.hide()

        self._append_log(f"[{state}] {error}" if error else f"[{state}]")

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------

    _MAX_LOG_LINES = 20

    def _append_log(self, line: str) -> None:
        import datetime

        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self._log_lines.append(f"{ts}  {line}")
        if len(self._log_lines) > self._MAX_LOG_LINES:
            self._log_lines = self._log_lines[-self._MAX_LOG_LINES :]
        self._log_view.setPlainText("\n".join(self._log_lines))
        # Scroll to bottom
        sb = self._log_view.verticalScrollBar()
        if sb:
            sb.setValue(sb.maximum())

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot()
    def _on_connect_clicked(self) -> None:
        tunnel_name: str = self._settings.value("vpn/tunnel_name", "privatenet")  # type: ignore[assignment]

        if self._state == CONNECTED:
            self._run_vpn_op("disconnect", tunnel_name)
        else:
            self._run_vpn_op("connect", tunnel_name)

    @Slot()
    def _on_import(self) -> None:
        config_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select WireGuard Configuration",
            str(Path.home()),
            "WireGuard Config (*.conf)",
        )
        if not config_path:
            return

        self._append_log(f"Importing config: {config_path}")
        tunnel_name = Path(config_path).stem
        self._settings.setValue("vpn/tunnel_name", tunnel_name)
        self._tunnel_label.setText(f"Tunnel name:  {tunnel_name}")
        self._run_vpn_op("import", tunnel_name, config_path)

    # ------------------------------------------------------------------
    # VPN worker launch
    # ------------------------------------------------------------------

    def _run_vpn_op(
        self,
        action: str,
        tunnel_name: str,
        config_path: Optional[str] = None,
    ) -> None:
        if self._thread and self._thread.isRunning():
            return

        if action == "connect":
            self._update_state(CONNECTING)
        elif action == "disconnect":
            self._update_state(DISCONNECTING)
        else:
            self._append_log(f"Starting '{action}' operation…")

        self._thread = QThread()
        worker = _VpnWorker(action, tunnel_name, config_path)
        worker.moveToThread(self._thread)

        worker.success.connect(self._on_vpn_success)
        worker.error.connect(self._on_vpn_error)
        worker.finished.connect(self._thread.quit)
        self._thread.started.connect(worker.run)

        self._thread.start()

    @Slot(str)
    def _on_vpn_success(self, message: str) -> None:
        self._append_log(f"✓ {message}")
        if "Connected" in message:
            self._update_state(CONNECTED)
        elif "Disconnected" in message:
            self._update_state(DISCONNECTED)
        elif "Imported" in message:
            self._update_state(self._state)

    @Slot(str)
    def _on_vpn_error(self, error: str) -> None:
        log.error("vpn_error", error=error)
        self._update_state(ERROR, error)
