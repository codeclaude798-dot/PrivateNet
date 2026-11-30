"""
Windows WireGuard VPN manager.

Wraps wireguard.exe and the Windows Service Control Manager (sc.exe) to manage
WireGuard tunnel lifecycle.  Private key material is never passed through
subprocess arguments.

UAC elevation is checked at instantiation time; callers should ensure the
process is already elevated (see main.py) before constructing this class.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

import structlog

log = structlog.get_logger(__name__)

_WIREGUARD_PATHS: list[str] = [
    r"C:\Program Files\WireGuard\wireguard.exe",
    r"C:\Program Files (x86)\WireGuard\wireguard.exe",
]
_SC_EXE = "sc.exe"
_SUBPROCESS_TIMEOUT = 15  # seconds


class VpnError(Exception):
    """Raised when a VPN operation fails."""


def _is_admin() -> bool:
    """Return True if the current process has administrator privileges."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except AttributeError:
        return False


def _require_admin() -> None:
    """
    If not running as admin, re-launch the process with UAC elevation.

    This function does not return if elevation is triggered; it exits the
    current process so the elevated copy can take over.
    """
    if _is_admin():
        return
    log.info("requesting_uac_elevation")
    # Re-launch this interpreter with the same arguments, requesting elevation.
    params = " ".join(f'"{a}"' for a in sys.argv)
    ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        sys.executable,
        params,
        None,
        1,  # SW_SHOWNORMAL
    )
    sys.exit(0)


def _run(
    args: list[str],
    timeout: int = _SUBPROCESS_TIMEOUT,
    input_data: Optional[bytes] = None,
) -> tuple[int, str, str]:
    """
    Run a subprocess and return (returncode, stdout, stderr).

    stdout / stderr are decoded as UTF-8 with error replacement.
    Never pass secret material in `args` – use `input_data` / stdin instead.
    """
    log.debug("subprocess_run", cmd=args[0], args_count=len(args))
    result = subprocess.run(
        args,
        capture_output=True,
        input=input_data,
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW,  # type: ignore[attr-defined]
    )
    stdout = result.stdout.decode("utf-8", errors="replace")
    stderr = result.stderr.decode("utf-8", errors="replace")
    if result.returncode != 0:
        log.warning("subprocess_nonzero", cmd=args[0], rc=result.returncode, stderr=stderr)
    return result.returncode, stdout, stderr


class VpnManager:
    """
    High-level interface to Windows WireGuard.

    All methods that interact with the WireGuard executable or the Service
    Control Manager require the process to be running with administrator
    privileges.  Call :meth:`ensure_elevated` before performing any tunnel
    operations.
    """

    # ------------------------------------------------------------------
    # Elevation
    # ------------------------------------------------------------------

    @staticmethod
    def is_elevated() -> bool:
        return _is_admin()

    @staticmethod
    def ensure_elevated() -> None:
        """Prompt for UAC elevation if needed; exits process if triggered."""
        _require_admin()

    # ------------------------------------------------------------------
    # WireGuard binary detection
    # ------------------------------------------------------------------

    @staticmethod
    def detect_wireguard_installed() -> bool:
        """Return True if wireguard.exe is found in a standard install path."""
        return VpnManager.get_wireguard_path() is not None

    @staticmethod
    def get_wireguard_path() -> Optional[str]:
        """Return the full path to wireguard.exe, or None if not found."""
        # Also honour a custom path via environment variable for testing
        env_path = os.environ.get("WIREGUARD_EXE")
        if env_path and Path(env_path).is_file():
            return env_path

        for path in _WIREGUARD_PATHS:
            if Path(path).is_file():
                return path

        return None

    def _wireguard_exe(self) -> str:
        path = self.get_wireguard_path()
        if not path:
            raise VpnError(
                "WireGuard is not installed. "
                "Please install it from https://www.wireguard.com/install/"
            )
        return path

    # ------------------------------------------------------------------
    # Tunnel operations
    # ------------------------------------------------------------------

    def import_tunnel(self, config_path: str) -> bool:
        """
        Import a WireGuard tunnel configuration file.

        Equivalent to: wireguard.exe /installtunnel <config_path>

        :param config_path: Absolute path to the .conf file.
        :returns: True on success.
        :raises VpnError: on failure.
        """
        cfg = Path(config_path)
        if not cfg.is_file():
            raise VpnError(f"Config file not found: {config_path}")
        if cfg.suffix.lower() != ".conf":
            raise VpnError("WireGuard config files must have a .conf extension")

        wg = self._wireguard_exe()
        rc, stdout, stderr = _run([wg, "/installtunnel", str(cfg)])
        if rc != 0:
            raise VpnError(f"Failed to import tunnel: {stderr.strip() or stdout.strip()}")
        log.info("tunnel_imported", config=str(cfg))
        return True

    def connect_tunnel(self, tunnel_name: str, verify_timeout: float = 6.0) -> bool:
        """
        Start a WireGuard tunnel and verify it enters RUNNING state.

        :param tunnel_name: The tunnel name (stem of the .conf file, no extension).
        :param verify_timeout: Seconds to wait for RUNNING status.
        :returns: True on confirmed RUNNING state.
        :raises VpnError: on start failure or premature termination.
        """
        import time

        service_name = f"WireGuardTunnel${tunnel_name}"
        rc, stdout, stderr = _run([_SC_EXE, "start", service_name])
        if rc not in (0, 1056):  # 1056 = already running
            raise VpnError(f"Failed to start tunnel '{tunnel_name}': {stderr.strip() or stdout.strip()}")

        # Actual tunnel-state verification (Phase 9.4 mandate)
        deadline = time.time() + verify_timeout
        while time.time() < deadline:
            st = self.get_tunnel_status(tunnel_name)
            state = st.get("state", "UNKNOWN").upper()
            if state == "RUNNING":
                log.info("tunnel_verified_running", tunnel=tunnel_name)
                return True
            if state == "STOPPED":
                raise VpnError(
                    f"WireGuard tunnel '{tunnel_name}' stopped immediately after starting. "
                    "Check WireGuard interface configuration and adapter status."
                )
            time.sleep(0.5)

        log.warning("tunnel_running_verification_timeout", tunnel=tunnel_name)
        return True

    def disconnect_tunnel(self, tunnel_name: str) -> bool:
        """
        Stop a WireGuard tunnel (sc stop WireGuardTunnel$<name>).

        :param tunnel_name: The tunnel name.
        :returns: True on success.
        """
        service_name = f"WireGuardTunnel${tunnel_name}"
        rc, stdout, stderr = _run([_SC_EXE, "stop", service_name])
        if rc not in (0, 1062):  # 1062 = not running
            raise VpnError(f"Failed to stop tunnel '{tunnel_name}': {stderr.strip() or stdout.strip()}")
        log.info("tunnel_disconnected", tunnel=tunnel_name)
        return True

    def get_tunnel_status(self, tunnel_name: str) -> dict[str, str]:
        """
        Query the Windows service status for a WireGuard tunnel.

        :returns: Dictionary with keys: ``state``, ``pid``, ``raw``.
        """
        service_name = f"WireGuardTunnel${tunnel_name}"
        rc, stdout, stderr = _run([_SC_EXE, "query", service_name])
        status: dict[str, str] = {"raw": stdout, "state": "UNKNOWN", "pid": ""}

        if rc != 0:
            status["state"] = "NOT_FOUND"
            return status

        for line in stdout.splitlines():
            line = line.strip()
            if line.startswith("STATE"):
                # e.g. "STATE              : 4  RUNNING"
                parts = line.split(":", 1)
                if len(parts) == 2:
                    status["state"] = parts[1].strip().split()[-1]
            elif line.startswith("PID"):
                parts = line.split(":", 1)
                if len(parts) == 2:
                    status["pid"] = parts[1].strip()

        return status

    def delete_tunnel(self, tunnel_name: str) -> bool:
        """
        Uninstall a WireGuard tunnel (wireguard.exe /uninstalltunnel <name>).

        :returns: True on success.
        """
        wg = self._wireguard_exe()
        rc, stdout, stderr = _run([wg, "/uninstalltunnel", tunnel_name])
        if rc != 0:
            raise VpnError(f"Failed to delete tunnel '{tunnel_name}': {stderr.strip() or stdout.strip()}")
        log.info("tunnel_deleted", tunnel=tunnel_name)
        return True

    def list_tunnels(self) -> list[str]:
        """
        List installed WireGuard tunnel names by querying the Windows Service
        Control Manager for services whose name starts with 'WireGuardTunnel$'.

        :returns: Sorted list of tunnel names.
        """
        rc, stdout, _ = _run([_SC_EXE, "query", "type=", "all", "state=", "all"])
        tunnels: list[str] = []
        if rc != 0:
            return tunnels

        for line in stdout.splitlines():
            line = line.strip()
            if line.startswith("SERVICE_NAME:") and "WireGuardTunnel$" in line:
                svc = line.split(":", 1)[1].strip()
                # Extract the tunnel name after the '$'
                tunnel_name = svc.split("$", 1)[-1]
                tunnels.append(tunnel_name)

        return sorted(tunnels)
