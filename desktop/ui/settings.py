"""
PrivateNet SettingsView – configuration and diagnostics management screen.

Allows configuring:
- Backend API server URL
- WireGuard configuration file path
- Tunnel name
- Auto-connect preference
- Stored credentials in system keyring
- Connection diagnostics & WireGuard status check
"""

from __future__ import annotations

import os
import sys
from typing import Optional

from PySide6.QtCore import QSettings, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QCheckBox,
)

import keyring
import structlog

from services.api_client import ApiClient
from services.vpn_manager import VpnManager

log = structlog.get_logger(__name__)

KEYRING_SERVICE = "PrivateNet"
KEYRING_USERNAME_KEY = "saved_username"
KEYRING_TOKEN_KEY = "auth_token"


class SettingsView(QWidget):
    """Configuration, Diagnostics, and Keyring credential management view."""

    settings_saved = Signal()

    def __init__(
        self,
        api_client: Optional[ApiClient] = None,
        vpn_manager: Optional[VpnManager] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._api_client = api_client
        self._vpn_manager = vpn_manager or VpnManager()
        self._qsettings = QSettings("PrivateNet", "PrivateNetClient")

        self._build_ui()
        self._load_settings()

    def _build_ui(self) -> None:
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # Header
        header = QLabel("Application Settings & Diagnostics")
        header.setStyleSheet("font-size: 20px; font-weight: bold; color: #89b4fa;")
        layout.addWidget(header)

        # --- Section 1: API Configuration ---
        api_group = QGroupBox("Backend API Server")
        api_layout = QFormLayout(api_group)
        api_layout.setSpacing(10)

        self.api_url_input = QLineEdit()
        self.api_url_input.setPlaceholderText("http://localhost:8000")
        api_layout.addRow("API Server URL:", self.api_url_input)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("admin")
        api_layout.addRow("Saved Username:", self.username_input)

        layout.addWidget(api_group)

        # --- Section 2: VPN Configuration ---
        vpn_group = QGroupBox("WireGuard VPN Parameters")
        vpn_layout = QFormLayout(vpn_group)
        vpn_layout.setSpacing(10)

        config_row = QHBoxLayout()
        self.config_path_input = QLineEdit()
        self.config_path_input.setPlaceholderText("C:\\Program Files\\WireGuard\\Data\\Configurations\\privatenet.conf")
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_config_file)
        config_row.addWidget(self.config_path_input)
        config_row.addWidget(browse_btn)
        vpn_layout.addRow("Config File Path:", config_row)

        self.tunnel_name_input = QLineEdit()
        self.tunnel_name_input.setPlaceholderText("privatenet")
        vpn_layout.addRow("Tunnel Name:", self.tunnel_name_input)

        self.autoconnect_checkbox = QCheckBox("Automatically connect when PrivateNet starts")
        vpn_layout.addRow("", self.autoconnect_checkbox)

        layout.addWidget(vpn_group)

        # --- Section 3: Diagnostics ---
        diag_group = QGroupBox("System & Network Diagnostics")
        diag_layout = QVBoxLayout(diag_group)
        diag_layout.setSpacing(10)

        self.diag_status_label = QLabel("Status: Ready to test")
        self.diag_status_label.setStyleSheet("color: #a6adc8; font-style: italic;")
        diag_layout.addWidget(self.diag_status_label)

        btn_row = QHBoxLayout()
        test_api_btn = QPushButton("Test API Connection")
        test_api_btn.clicked.connect(self._test_api_connection)
        check_wg_btn = QPushButton("Check WireGuard Status")
        check_wg_btn.clicked.connect(self._check_wireguard_status)
        btn_row.addWidget(test_api_btn)
        btn_row.addWidget(check_wg_btn)
        diag_layout.addLayout(btn_row)

        layout.addWidget(diag_group)

        # --- Actions (Save / Reset) ---
        actions_row = QHBoxLayout()
        actions_row.addStretch()

        reset_btn = QPushButton("Reset to Defaults")
        reset_btn.setStyleSheet("background-color: #45475a; color: #cdd6f4;")
        reset_btn.clicked.connect(self._reset_defaults)

        save_btn = QPushButton("Save Settings")
        save_btn.setStyleSheet("background-color: #89b4fa; color: #11111b; font-weight: bold;")
        save_btn.clicked.connect(self._save_settings)

        actions_row.addWidget(reset_btn)
        actions_row.addWidget(save_btn)
        layout.addLayout(actions_row)

        layout.addStretch()

        scroll.setWidget(container)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _load_settings(self) -> None:
        """Load values from QSettings and Keyring."""
        api_url = self._qsettings.value("api_url", "http://localhost:8000")
        tunnel_name = self._qsettings.value("tunnel_name", "privatenet")
        config_path = self._qsettings.value("config_path", "")
        autoconnect = self._qsettings.value("autoconnect", False, type=bool)

        self.api_url_input.setText(str(api_url))
        self.tunnel_name_input.setText(str(tunnel_name))
        self.config_path_input.setText(str(config_path))
        self.autoconnect_checkbox.setChecked(autoconnect)

        try:
            saved_user = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME_KEY) or ""
            self.username_input.setText(saved_user)
        except Exception as e:
            log.warning("Keyring access failed on load", error=str(e))

    def _save_settings(self) -> None:
        """Persist settings to QSettings and Keyring."""
        api_url = self.api_url_input.text().strip()
        tunnel_name = self.tunnel_name_input.text().strip() or "privatenet"
        config_path = self.config_path_input.text().strip()
        autoconnect = self.autoconnect_checkbox.isChecked()
        username = self.username_input.text().strip()

        if not api_url.startswith("http://") and not api_url.startswith("https://"):
            QMessageBox.warning(self, "Invalid URL", "API URL must start with http:// or https://")
            return

        self._qsettings.setValue("api_url", api_url)
        self._qsettings.setValue("tunnel_name", tunnel_name)
        self._qsettings.setValue("config_path", config_path)
        self._qsettings.setValue("autoconnect", autoconnect)

        try:
            if username:
                keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME_KEY, username)
        except Exception as e:
            log.warning("Keyring save failed", error=str(e))

        if self._api_client:
            self._api_client.base_url = api_url

        self.settings_saved.emit()
        QMessageBox.information(self, "Settings Saved", "Application settings have been updated successfully.")

    def _reset_defaults(self) -> None:
        reply = QMessageBox.question(
            self,
            "Reset Settings",
            "Are you sure you want to restore default configuration?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.api_url_input.setText("http://localhost:8000")
            self.tunnel_name_input.setText("privatenet")
            self.config_path_input.setText("")
            self.autoconnect_checkbox.setChecked(False)
            self._save_settings()

    def _browse_config_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select WireGuard Configuration File",
            os.path.expanduser("~"),
            "WireGuard Config Files (*.conf);;All Files (*.*)",
        )
        if path:
            self.config_path_input.setText(path)

    def _test_api_connection(self) -> None:
        self.diag_status_label.setText("Testing API connection...")
        self.diag_status_label.setStyleSheet("color: #f9e2af;")
        QApplication.processEvents()

        import urllib.request
        import json

        api_url = self.api_url_input.text().strip().rstrip("/")
        health_url = f"{api_url}/api/health"

        try:
            req = urllib.request.Request(health_url, headers={"User-Agent": "PrivateNet-Diagnostics"})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    app_status = data.get("status", "ok")
                    ver = data.get("version", "unknown")
                    self.diag_status_label.setText(f"✓ API reachable: status={app_status}, version={ver}")
                    self.diag_status_label.setStyleSheet("color: #a6e3a1; font-weight: bold;")
                else:
                    self.diag_status_label.setText(f"✗ Unexpected response code: {resp.status}")
                    self.diag_status_label.setStyleSheet("color: #f38ba8;")
        except Exception as e:
            self.diag_status_label.setText(f"✗ Connection failed: {str(e)}")
            self.diag_status_label.setStyleSheet("color: #f38ba8;")

    def _check_wireguard_status(self) -> None:
        installed = self._vpn_manager.detect_wireguard_installed()
        wg_path = self._vpn_manager.get_wireguard_path()
        if installed:
            self.diag_status_label.setText(f"✓ WireGuard detected at: {wg_path}")
            self.diag_status_label.setStyleSheet("color: #a6e3a1; font-weight: bold;")
        else:
            self.diag_status_label.setText("✗ WireGuard client not found in Program Files. (Mock mode available)")
            self.diag_status_label.setStyleSheet("color: #f9e2af;")
