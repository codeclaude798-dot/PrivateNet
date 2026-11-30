"""
PrivateNet Desktop Application entry point.

Initialises the PySide6 Qt application, applies dark styling, manages
credentials, and launches MainWindow with system tray integration.
"""

from __future__ import annotations

import ctypes
import os
import signal
import sys

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QIcon, QPalette, QColor
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

import keyring
import structlog

from services.api_client import ApiClient, AuthError, ApiError, ConnectionError
from services.vpn_manager import VpnManager
from ui.main_window import MainWindow, DARK_QSS

log = structlog.get_logger(__name__)

KEYRING_SERVICE = "PrivateNet"
KEYRING_USERNAME_KEY = "saved_username"
KEYRING_TOKEN_KEY = "auth_token"


def is_admin() -> bool:
    """Check if the current process is running with administrative privileges."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except Exception:
        return False


class LoginDialog(QDialog):
    """Modal dialog prompting user for credentials when none are stored."""

    def __init__(self, api_client: ApiClient, parent=None):
        super().__init__(parent)
        self.api_client = api_client
        self.setWindowTitle("PrivateNet – Authentication")
        self.setFixedSize(360, 220)
        self.setStyleSheet(DARK_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Sign in to PrivateNet Server")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #89b4fa;")
        layout.addWidget(title)

        form = QFormLayout()
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("admin")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("password")

        form.addRow("Username:", self.username_input)
        form.addRow("Password:", self.password_input)
        layout.addLayout(form)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #f38ba8; font-size: 12px;")
        layout.addWidget(self.error_label)

        btn_row = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        self.login_btn = QPushButton("Sign In")
        self.login_btn.setStyleSheet("background-color: #89b4fa; color: #11111b; font-weight: bold;")
        self.login_btn.clicked.connect(self._handle_login)

        btn_row.addStretch()
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.login_btn)
        layout.addLayout(btn_row)

    def _handle_login(self) -> None:
        user = self.username_input.text().strip()
        pwd = self.password_input.text().strip()
        if not user or not pwd:
            self.error_label.setText("Please enter username and password")
            return

        self.login_btn.setEnabled(False)
        self.login_btn.setText("Signing in...")
        QApplication.processEvents()

        try:
            token = self.api_client.login_sync(user, pwd)
            keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME_KEY, user)
            keyring.set_password(KEYRING_SERVICE, KEYRING_TOKEN_KEY, token)
            self.accept()
        except AuthError as e:
            self.error_label.setText("Invalid username or password")
            self.login_btn.setEnabled(True)
            self.login_btn.setText("Sign In")
        except Exception as e:
            self.error_label.setText(f"Connection failed: {str(e)[:40]}")
            self.login_btn.setEnabled(True)
            self.login_btn.setText("Sign In")


def main() -> int:
    # Ensure graceful SIGINT handling in Qt
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    app = QApplication(sys.argv)
    app.setApplicationName("PrivateNet")
    app.setOrganizationName("PrivateNet")
    app.setOrganizationDomain("privatenet.local")
    app.setStyleSheet(DARK_QSS)

    settings = QSettings("PrivateNet", "PrivateNetClient")
    api_url = str(settings.value("api_url", "http://localhost:8000"))

    # Initialise API client and VPN manager
    api_client = ApiClient(base_url=api_url)
    vpn_manager = VpnManager()

    # Load stored token if present
    try:
        stored_token = keyring.get_password(KEYRING_SERVICE, KEYRING_TOKEN_KEY)
        if stored_token:
            api_client.set_auth_token(stored_token)
    except Exception as e:
        log.warning("Could not access keyring on startup", error=str(e))

    window = MainWindow(api_client=api_client, vpn_manager=vpn_manager)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
