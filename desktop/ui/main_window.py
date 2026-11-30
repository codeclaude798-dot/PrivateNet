"""
PrivateNet MainWindow – top-level application window.

Features:
- Complete dark-theme QSS stylesheet
- System tray icon with context menu (Show / Connect / Disconnect / Quit)
- Stacked-widget + sidebar navigation
- Menu bar (File / View / Help)
- Window size/position persistence via QSettings
- Close event minimises to tray rather than quitting
- Dev-mode banner when PRIVATENET_DEV env var is set
"""

from __future__ import annotations

import os
import sys
from typing import Optional

from PySide6.QtCore import QSettings, QSize, QPoint, Qt, Slot
from PySide6.QtGui import QAction, QCloseEvent, QIcon, QPixmap, QColor
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import structlog

from ui.dashboard import DashboardWidget
from ui.connection_view import ConnectionView
from ui.devices_view import DevicesView
from ui.settings import SettingsView

log = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Dark-theme QSS
# ---------------------------------------------------------------------------

DARK_QSS = """
/* ── Global ─────────────────────────────────────────────────────────────── */
QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #1e1e2e;
}

/* ── Sidebar ─────────────────────────────────────────────────────────────── */
#Sidebar {
    background-color: #181825;
    border-right: 1px solid #313244;
    min-width: 180px;
    max-width: 180px;
}

#SidebarButton {
    background-color: transparent;
    color: #cdd6f4;
    border: none;
    padding: 12px 20px;
    text-align: left;
    font-size: 13px;
}

#SidebarButton:hover {
    background-color: #313244;
    border-radius: 6px;
}

#SidebarButton:checked {
    background-color: #45475a;
    color: #89b4fa;
    border-left: 3px solid #89b4fa;
    border-radius: 0px;
}

/* ── Menu bar ────────────────────────────────────────────────────────────── */
QMenuBar {
    background-color: #181825;
    color: #cdd6f4;
    border-bottom: 1px solid #313244;
}

QMenuBar::item:selected {
    background-color: #313244;
}

QMenu {
    background-color: #181825;
    border: 1px solid #313244;
}

QMenu::item:selected {
    background-color: #45475a;
}

/* ── Status bar ──────────────────────────────────────────────────────────── */
QStatusBar {
    background-color: #181825;
    color: #6c7086;
    border-top: 1px solid #313244;
    font-size: 11px;
}

/* ── Buttons ─────────────────────────────────────────────────────────────── */
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 16px;
}

QPushButton:hover {
    background-color: #45475a;
}

QPushButton:pressed {
    background-color: #585b70;
}

QPushButton:disabled {
    background-color: #1e1e2e;
    color: #585b70;
    border: 1px solid #313244;
}

/* Primary action button */
QPushButton[role="primary"] {
    background-color: #89b4fa;
    color: #1e1e2e;
    font-weight: bold;
    border: none;
}

QPushButton[role="primary"]:hover {
    background-color: #74c7ec;
}

QPushButton[role="danger"] {
    background-color: #f38ba8;
    color: #1e1e2e;
    font-weight: bold;
    border: none;
}

QPushButton[role="danger"]:hover {
    background-color: #eba0ac;
}

/* ── Line edit ───────────────────────────────────────────────────────────── */
QLineEdit {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 5px 10px;
    color: #cdd6f4;
}

QLineEdit:focus {
    border: 1px solid #89b4fa;
}

/* ── Tables ──────────────────────────────────────────────────────────────── */
QTableWidget {
    background-color: #181825;
    gridline-color: #313244;
    alternate-background-color: #1e1e2e;
    border: none;
}

QHeaderView::section {
    background-color: #313244;
    color: #a6adc8;
    padding: 6px 10px;
    border: none;
    border-bottom: 1px solid #45475a;
    font-weight: bold;
    font-size: 11px;
    text-transform: uppercase;
}

QTableWidget::item:selected {
    background-color: #45475a;
    color: #cdd6f4;
}

/* ── ScrollBar ───────────────────────────────────────────────────────────── */
QScrollBar:vertical {
    background: #1e1e2e;
    width: 8px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #585b70;
    border-radius: 4px;
    min-height: 20px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

/* ── Checkboxes ──────────────────────────────────────────────────────────── */
QCheckBox {
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 3px;
    border: 1px solid #585b70;
    background: #181825;
}

QCheckBox::indicator:checked {
    background: #89b4fa;
    border-color: #89b4fa;
}

/* ── GroupBox ────────────────────────────────────────────────────────────── */
QGroupBox {
    border: 1px solid #313244;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 8px;
    font-weight: bold;
    color: #89b4fa;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
}

/* ── Labels ──────────────────────────────────────────────────────────────── */
QLabel[role="heading"] {
    font-size: 16px;
    font-weight: bold;
    color: #cdd6f4;
}

QLabel[role="subheading"] {
    font-size: 11px;
    color: #6c7086;
}

/* ── Dev banner ──────────────────────────────────────────────────────────── */
#DevBanner {
    background-color: #f9e2af;
    color: #1e1e2e;
    font-weight: bold;
    font-size: 11px;
    padding: 3px 8px;
    border-bottom: 1px solid #fab387;
}

/* ── TextEdit (logs) ─────────────────────────────────────────────────────── */
QTextEdit {
    background-color: #11111b;
    color: #a6e3a1;
    border: 1px solid #313244;
    border-radius: 6px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 11px;
}
"""


def _make_placeholder_icon(color: str = "#89b4fa") -> QIcon:
    """Create a simple coloured square as a placeholder app icon."""
    pix = QPixmap(32, 32)
    pix.fill(QColor(color))
    return QIcon(pix)


# ---------------------------------------------------------------------------
# Sidebar navigation button
# ---------------------------------------------------------------------------


class _NavButton(QPushButton):
    def __init__(self, label: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(label, parent)
        self.setObjectName("SidebarButton")
        self.setCheckable(True)
        self.setFlat(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(44)


# ---------------------------------------------------------------------------
# MainWindow
# ---------------------------------------------------------------------------


class MainWindow(QMainWindow):
    """PrivateNet main application window."""

    def __init__(
        self,
        api_client: Optional[Any] = None,
        vpn_manager: Optional[Any] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._api_client = api_client
        self._vpn_manager = vpn_manager
        self._settings = QSettings("PrivateNet", "Desktop")
        self._tray: Optional[QSystemTrayIcon] = None

        self.setWindowTitle("PrivateNet")
        self.setMinimumSize(QSize(900, 600))

        self._apply_stylesheet()
        self._build_menu_bar()
        self._build_central_widget()
        self._build_status_bar()
        self._build_tray()
        self._restore_geometry()

        log.info("main_window_created")

    # ------------------------------------------------------------------
    # Style
    # ------------------------------------------------------------------

    def _apply_stylesheet(self) -> None:
        self.setStyleSheet(DARK_QSS)

    # ------------------------------------------------------------------
    # Menu bar
    # ------------------------------------------------------------------

    def _build_menu_bar(self) -> None:
        mb = self.menuBar()
        assert mb is not None

        # File
        file_menu: QMenu = mb.addMenu("&File")
        act_min = QAction("Minimise to Tray", self)
        act_min.triggered.connect(self.hide)
        file_menu.addAction(act_min)
        file_menu.addSeparator()
        act_quit = QAction("&Quit", self)
        act_quit.setShortcut("Ctrl+Q")
        act_quit.triggered.connect(self._on_quit)
        file_menu.addAction(act_quit)

        # View
        view_menu: QMenu = mb.addMenu("&View")
        act_dash = QAction("Dashboard", self)
        act_dash.triggered.connect(lambda: self._navigate(0))
        view_menu.addAction(act_dash)
        act_conn = QAction("Connection", self)
        act_conn.triggered.connect(lambda: self._navigate(1))
        view_menu.addAction(act_conn)
        act_dev = QAction("Devices", self)
        act_dev.triggered.connect(lambda: self._navigate(2))
        view_menu.addAction(act_dev)
        act_set = QAction("Settings", self)
        act_set.triggered.connect(lambda: self._navigate(3))
        view_menu.addAction(act_set)

        # Help
        help_menu: QMenu = mb.addMenu("&Help")
        act_about = QAction("About PrivateNet", self)
        act_about.triggered.connect(self._on_about)
        help_menu.addAction(act_about)

    # ------------------------------------------------------------------
    # Central widget
    # ------------------------------------------------------------------

    def _build_central_widget(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Dev-mode banner
        if os.environ.get("PRIVATENET_DEV"):
            banner = QLabel("⚠  DEVELOPMENT MODE – not for production use")
            banner.setObjectName("DevBanner")
            banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
            root_layout.addWidget(banner)

        # Main content (sidebar + stack)
        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Sidebar
        sidebar = self._build_sidebar()
        content_layout.addWidget(sidebar)

        # Page stack
        self._stack = QStackedWidget()
        self._dashboard = DashboardWidget()
        self._connection_view = ConnectionView()
        self._devices_view = DevicesView()
        self._settings_view = SettingsView()

        self._stack.addWidget(self._dashboard)
        self._stack.addWidget(self._connection_view)
        self._stack.addWidget(self._devices_view)
        self._stack.addWidget(self._settings_view)
        content_layout.addWidget(self._stack, 1)

        root_layout.addWidget(content, 1)
        self.setCentralWidget(root)

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(8, 16, 8, 16)
        layout.setSpacing(4)

        # App logo / title
        title = QLabel("🔐 PrivateNet")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #89b4fa; padding: 8px 12px 16px;")
        layout.addWidget(title)

        self._nav_buttons: list[_NavButton] = []
        nav_items = [
            ("📊  Dashboard", 0),
            ("🔗  Connection", 1),
            ("💻  Devices", 2),
            ("⚙️  Settings", 3),
        ]
        for label, index in nav_items:
            btn = _NavButton(label)
            btn.clicked.connect(lambda checked, i=index: self._navigate(i))
            self._nav_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

        # Version label at bottom
        version_label = QLabel("v1.0.0")
        version_label.setStyleSheet("color: #585b70; font-size: 10px; padding: 4px 12px;")
        layout.addWidget(version_label)

        # Select first by default
        self._nav_buttons[0].setChecked(True)
        return sidebar

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------

    def _build_status_bar(self) -> None:
        sb = QStatusBar()
        sb.showMessage("Ready")
        self.setStatusBar(sb)
        self._status_bar = sb

    def set_status(self, message: str) -> None:
        self._status_bar.showMessage(message)

    # ------------------------------------------------------------------
    # System tray
    # ------------------------------------------------------------------

    def _build_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            log.warning("system_tray_not_available")
            return

        icon = _make_placeholder_icon()
        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip("PrivateNet")

        menu = QMenu()
        act_show = QAction("Show", self)
        act_show.triggered.connect(self.show_and_raise)
        menu.addAction(act_show)

        menu.addSeparator()

        act_connect = QAction("Connect", self)
        act_connect.triggered.connect(self._tray_connect)
        menu.addAction(act_connect)

        act_disconnect = QAction("Disconnect", self)
        act_disconnect.triggered.connect(self._tray_disconnect)
        menu.addAction(act_disconnect)

        menu.addSeparator()

        act_quit = QAction("Quit", self)
        act_quit.triggered.connect(self._on_quit)
        menu.addAction(act_quit)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    @Slot(int)
    def _navigate(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setChecked(i == index)

    # ------------------------------------------------------------------
    # Geometry persistence
    # ------------------------------------------------------------------

    def _restore_geometry(self) -> None:
        pos: QPoint = self._settings.value("window/pos", QPoint(100, 100))  # type: ignore[assignment]
        size: QSize = self._settings.value("window/size", QSize(1024, 680))  # type: ignore[assignment]
        self.resize(size)
        self.move(pos)

    def _save_geometry(self) -> None:
        self._settings.setValue("window/pos", self.pos())
        self._settings.setValue("window/size", self.size())

    # ------------------------------------------------------------------
    # Slots / event handlers
    # ------------------------------------------------------------------

    @Slot()
    def show_and_raise(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    @Slot()
    def _tray_connect(self) -> None:
        self._navigate(1)
        self.show_and_raise()

    @Slot()
    def _tray_disconnect(self) -> None:
        self._navigate(1)
        self.show_and_raise()

    @Slot(QSystemTrayIcon.ActivationReason)
    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            if self.isVisible():
                self.hide()
            else:
                self.show_and_raise()

    @Slot()
    def _on_about(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.about(
            self,
            "About PrivateNet",
            "<h3>PrivateNet VPN Manager</h3>"
            "<p>Version 1.0.0</p>"
            "<p>A WireGuard-based VPN management client.</p>",
        )

    @Slot()
    def _on_quit(self) -> None:
        self._save_geometry()
        if self._tray:
            self._tray.hide()
        QApplication.quit()

    # Override close event: minimise to tray instead of quitting
    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        if self._tray and self._tray.isVisible():
            self.hide()
            self._tray.showMessage(
                "PrivateNet",
                "Application minimised to tray. Right-click the tray icon to quit.",
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
            event.ignore()
        else:
            self._save_geometry()
            event.accept()
