"""
Devices view – lists registered VPN devices and allows removal.

Columns: Name | VPN IP | Status | Last Seen | Bytes Sent | Bytes Received
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from PySide6.QtCore import Qt, QThread, Signal, QObject, Slot
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import structlog

from services.system_monitor import format_bytes

log = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Async fetch worker
# ---------------------------------------------------------------------------


class _DevicesFetchWorker(QObject):
    devices_ready = Signal(list)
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
                devices = await client.get_devices()
                self.devices_ready.emit(devices)
        except (ApiError, ConnErr) as exc:
            self.error.emit(str(exc))
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))


# ---------------------------------------------------------------------------
# Async delete worker
# ---------------------------------------------------------------------------


class _DeleteWorker(QObject):
    success = Signal(str)
    error = Signal(str)
    finished = Signal()

    def __init__(self, device_id: str, base_url: str = "http://localhost:8000") -> None:
        super().__init__()
        self._device_id = device_id
        self._base_url = base_url

    @Slot()
    def run(self) -> None:
        asyncio.run(self._delete())
        self.finished.emit()

    async def _delete(self) -> None:
        from services.api_client import ApiClient, ApiError, ConnectionError as ConnErr

        try:
            async with ApiClient(self._base_url) as client:
                await client.delete_device(self._device_id)
                self.success.emit(self._device_id)
        except (ApiError, ConnErr) as exc:
            self.error.emit(str(exc))
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))


# ---------------------------------------------------------------------------
# Column indices
# ---------------------------------------------------------------------------

COL_NAME = 0
COL_VPN_IP = 1
COL_STATUS = 2
COL_LAST_SEEN = 3
COL_BYTES_SENT = 4
COL_BYTES_RECV = 5

COLUMNS = ["Name", "VPN IP", "Status", "Last Seen", "Bytes Sent", "Bytes Received"]


# ---------------------------------------------------------------------------
# Devices view
# ---------------------------------------------------------------------------


class DevicesView(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._devices: list[dict[str, Any]] = []
        self._thread: Optional[QThread] = None
        self._build_ui()
        self.refresh()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(12)

        # Header
        hdr_row = QHBoxLayout()
        title = QLabel("Devices")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #cdd6f4;")
        hdr_row.addWidget(title)
        hdr_row.addStretch()

        self._status_label = QLabel("")
        self._status_label.setStyleSheet("color: #6c7086; font-size: 11px;")
        hdr_row.addWidget(self._status_label)

        self._refresh_btn = QPushButton("⟳  Refresh")
        self._refresh_btn.clicked.connect(self.refresh)
        hdr_row.addWidget(self._refresh_btn)

        self._remove_btn = QPushButton("🗑  Remove Device")
        self._remove_btn.setProperty("role", "danger")
        self._remove_btn.setEnabled(False)
        self._remove_btn.clicked.connect(self._on_remove)
        hdr_row.addWidget(self._remove_btn)
        root.addLayout(hdr_row)

        # Table
        self._table = QTableWidget(0, len(COLUMNS))
        self._table.setHorizontalHeaderLabels(COLUMNS)
        self._table.horizontalHeader().setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(COL_VPN_IP, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(COL_STATUS, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(COL_LAST_SEEN, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(COL_BYTES_SENT, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(COL_BYTES_RECV, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().hide()
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        root.addWidget(self._table)

    # ------------------------------------------------------------------
    # Data population
    # ------------------------------------------------------------------

    def _populate_table(self, devices: list[dict[str, Any]]) -> None:
        self._devices = devices
        self._table.setRowCount(0)

        for row_idx, dev in enumerate(devices):
            self._table.insertRow(row_idx)

            name_item = QTableWidgetItem(str(dev.get("name", "—")))
            name_item.setData(Qt.ItemDataRole.UserRole, dev.get("id", ""))
            self._table.setItem(row_idx, COL_NAME, name_item)

            self._table.setItem(row_idx, COL_VPN_IP, QTableWidgetItem(str(dev.get("vpn_ip", "—"))))

            status = str(dev.get("status", "unknown"))
            status_item = QTableWidgetItem(status)
            if status.lower() == "online":
                status_item.setForeground(Qt.GlobalColor.green)
            elif status.lower() == "offline":
                status_item.setForeground(Qt.GlobalColor.red)
            self._table.setItem(row_idx, COL_STATUS, status_item)

            self._table.setItem(row_idx, COL_LAST_SEEN, QTableWidgetItem(str(dev.get("last_seen", "—"))))
            self._table.setItem(row_idx, COL_BYTES_SENT, QTableWidgetItem(format_bytes(dev.get("bytes_sent", 0))))
            self._table.setItem(row_idx, COL_BYTES_RECV, QTableWidgetItem(format_bytes(dev.get("bytes_recv", 0))))

        count = len(devices)
        self._status_label.setText(f"{count} device{'s' if count != 1 else ''}")

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------

    @Slot()
    def refresh(self) -> None:
        if self._thread and self._thread.isRunning():
            return

        self._refresh_btn.setEnabled(False)
        self._status_label.setText("Loading…")

        self._thread = QThread()
        worker = _DevicesFetchWorker()
        worker.moveToThread(self._thread)

        worker.devices_ready.connect(self._on_devices_ready)
        worker.error.connect(self._on_fetch_error)
        worker.finished.connect(self._thread.quit)
        worker.finished.connect(self._on_fetch_done)
        self._thread.started.connect(worker.run)
        self._thread.start()

    @Slot(list)
    def _on_devices_ready(self, devices: list[dict[str, Any]]) -> None:
        self._populate_table(devices)

    @Slot(str)
    def _on_fetch_error(self, error: str) -> None:
        log.warning("devices_fetch_error", error=error)
        self._status_label.setText(f"Error: {error}")

    @Slot()
    def _on_fetch_done(self) -> None:
        self._refresh_btn.setEnabled(True)

    # ------------------------------------------------------------------
    # Selection & removal
    # ------------------------------------------------------------------

    @Slot()
    def _on_selection_changed(self) -> None:
        has_selection = bool(self._table.selectedItems())
        self._remove_btn.setEnabled(has_selection)

    @Slot()
    def _on_remove(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            return

        row = rows[0].row()
        name_item = self._table.item(row, COL_NAME)
        if name_item is None:
            return

        device_name = name_item.text()
        device_id: str = name_item.data(Qt.ItemDataRole.UserRole)

        reply = QMessageBox.question(
            self,
            "Remove Device",
            f"Are you sure you want to remove device <b>{device_name}</b>?<br>"
            "This will revoke its VPN access immediately.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        self._remove_btn.setEnabled(False)
        del_thread = QThread()
        del_worker = _DeleteWorker(device_id)
        del_worker.moveToThread(del_thread)

        del_worker.success.connect(lambda _: self.refresh())
        del_worker.error.connect(lambda e: QMessageBox.critical(self, "Error", f"Failed to remove device:\n{e}"))
        del_worker.finished.connect(del_thread.quit)
        del_thread.started.connect(del_worker.run)
        del_thread.start()

        # Keep reference alive
        self._del_thread = del_thread
