"""
WireGuard abstraction service for PrivateNet.

In DEV_MODE all operations return clearly-labelled mock data so the backend
can be developed and tested without a real WireGuard installation.

Security notes:
  - Private keys are NEVER logged or returned.
  - All subprocess calls use a fixed argument list (no shell=True).
  - Command output is captured and sanitised before use.
"""
from __future__ import annotations

import asyncio
import ipaddress
import shutil
import textwrap
from datetime import datetime, timezone
from typing import Optional

import structlog

from app.config import settings
from app.schemas import PeerStats, PeerStatus

log = structlog.get_logger(__name__)


class WireGuardService:
    """High-level WireGuard management service."""

    def __init__(self) -> None:
        self._dev_mode: bool = settings.DEV_MODE
        self._interface: str = settings.WG_INTERFACE

    # ── Detection ──────────────────────────────────────────────────────────

    def detect_wireguard_installed(self) -> bool:
        """Return True if the ``wg`` binary is discoverable on PATH or default Windows location."""
        import os
        return shutil.which("wg") is not None or os.path.exists(r"C:\Program Files\WireGuard\wg.exe")

    def _cmd(self, binary: str, *args: str) -> list[str]:
        """Construct command list, resolving Windows location and adding sudo -n if needed on Linux."""
        import os, sys
        resolved_binary = binary
        if sys.platform == "win32" and binary == "wg":
            win_wg = r"C:\Program Files\WireGuard\wg.exe"
            if os.path.exists(win_wg) and not shutil.which("wg"):
                resolved_binary = win_wg
        if hasattr(os, "geteuid") and os.geteuid() != 0 and shutil.which("sudo"):
            return ["sudo", "-n", resolved_binary, *args]
        return [resolved_binary, *args]

    # ── Interface status ───────────────────────────────────────────────────

    async def get_interface_status(self, interface: Optional[str] = None) -> dict:
        """
        Return a dict describing the named interface.

        In DEV_MODE a mock response is returned; real mode executes
        ``wg show <interface>`` and parses its output.
        """
        iface = interface or self._interface

        if self._dev_mode:
            return self._mock_interface_status(iface)

        if not self.detect_wireguard_installed():
            log.warning("wireguard.not_installed")
            return {"interface": iface, "is_up": False, "error": "wg binary not found"}

        try:
            proc = await asyncio.create_subprocess_exec(
                *self._cmd("wg", "show", iface),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5.0)
        except FileNotFoundError:
            return {"interface": iface, "is_up": False, "error": "wg binary not found"}
        except asyncio.TimeoutError:
            return {"interface": iface, "is_up": False, "error": "wg show timed out"}

        if proc.returncode != 0:
            return {
                "interface": iface,
                "is_up": False,
                "error": stderr.decode(errors="replace").strip(),
            }

        return self._parse_wg_show(iface, stdout.decode(errors="replace"))

    def _parse_wg_show(self, iface: str, output: str) -> dict:
        """Parse ``wg show`` text output into a dict."""
        result: dict = {"interface": iface, "is_up": True, "peers": []}
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("listening port:"):
                result["listen_port"] = int(line.split(":")[-1].strip())
            elif line.startswith("public key:"):
                result["public_key"] = line.split(":", 1)[-1].strip()
        return result

    def _mock_interface_status(self, iface: str) -> dict:
        return {
            "interface": iface,
            "is_up": True,
            "listen_port": 51820,
            "public_key": "MOCK_SERVER_PUBLIC_KEY_DO_NOT_USE==",
            "connected_peers": 2,
            "_mock": True,
        }

    # ── Peer listing ───────────────────────────────────────────────────────

    async def get_peers(self) -> list[PeerStatus]:
        """Return a list of peer statuses."""
        if self._dev_mode:
            return self._mock_peers()

        if not self.detect_wireguard_installed():
            return []

        try:
            proc = await asyncio.create_subprocess_exec(
                *self._cmd("wg", "show", self._interface, "dump"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5.0)
        except (FileNotFoundError, asyncio.TimeoutError):
            return []

        peers: list[PeerStatus] = []
        lines = stdout.decode(errors="replace").splitlines()
        # First line is the server itself; skip it.
        for line in lines[1:]:
            parts = line.split("\t")
            if len(parts) < 7:
                continue
            pub_key, _preshared, endpoint, allowed_ips, last_hs, rx, tx = parts[:7]
            ts = None
            try:
                ts_epoch = int(last_hs)
                if ts_epoch:
                    ts = datetime.fromtimestamp(ts_epoch, tz=timezone.utc)
            except ValueError:
                pass
            ip = allowed_ips.split("/")[0] if "/" in allowed_ips else allowed_ips
            peers.append(
                PeerStatus(
                    public_key=pub_key,
                    vpn_ip=ip,
                    is_connected=ts is not None,
                    endpoint=endpoint if endpoint != "(none)" else None,
                    stats=PeerStats(
                        bytes_sent=int(tx) if tx.isdigit() else 0,
                        bytes_received=int(rx) if rx.isdigit() else 0,
                        last_handshake=ts,
                    ),
                )
            )
        return peers

    def _mock_peers(self) -> list[PeerStatus]:
        return [
            PeerStatus(
                public_key="MOCK_PEER_KEY_ALPHA_DO_NOT_USE00000000000=",
                vpn_ip="10.8.0.2",
                is_connected=True,
                endpoint="203.0.113.10:51820",
                stats=PeerStats(
                    bytes_sent=1_048_576,
                    bytes_received=5_242_880,
                    last_handshake=datetime.now(timezone.utc),
                ),
            ),
            PeerStatus(
                public_key="MOCK_PEER_KEY_BETA_DO_NOT_USE000000000000=",
                vpn_ip="10.8.0.3",
                is_connected=False,
                endpoint=None,
                stats=PeerStats(bytes_sent=0, bytes_received=0, last_handshake=None),
            ),
        ]

    # ── Peer management ───────────────────────────────────────────────────

    async def add_peer(
        self, public_key: str, vpn_ip: str, allowed_ips: Optional[str] = None
    ) -> bool:
        """
        Add a WireGuard peer.

        In DEV_MODE logs the intent and returns True without touching the
        system.  In production, runs ``wg set`` then persists with ``wg-quick
        save`` (requires root / CAP_NET_ADMIN).
        """
        _allowed = allowed_ips or f"{vpn_ip}/32"
        if self._dev_mode:
            log.info(
                "wireguard.add_peer.mock",
                public_key=public_key[:8] + "…",
                vpn_ip=vpn_ip,
            )
            return True

        try:
            proc = await asyncio.create_subprocess_exec(
                *self._cmd("wg", "set", self._interface, "peer", public_key, "allowed-ips", _allowed),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=10.0)
            if proc.returncode != 0:
                log.error(
                    "wireguard.add_peer.failed",
                    error=stderr.decode(errors="replace").strip(),
                )
                return False
            await self._save_config()
            return True
        except (FileNotFoundError, asyncio.TimeoutError) as exc:
            log.error("wireguard.add_peer.error", error=str(exc))
            return False

    async def remove_peer(self, public_key: str) -> bool:
        """Remove a peer by its public key."""
        if self._dev_mode:
            log.info("wireguard.remove_peer.mock", public_key=public_key[:8] + "…")
            return True

        try:
            proc = await asyncio.create_subprocess_exec(
                *self._cmd("wg", "set", self._interface, "peer", public_key, "remove"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=10.0)
            if proc.returncode != 0:
                log.error(
                    "wireguard.remove_peer.failed",
                    error=stderr.decode(errors="replace").strip(),
                )
                return False
            await self._save_config()
            return True
        except (FileNotFoundError, asyncio.TimeoutError) as exc:
            log.error("wireguard.remove_peer.error", error=str(exc))
            return False

    async def _save_config(self) -> None:
        """Persist live WireGuard state back to the config file."""
        try:
            proc = await asyncio.create_subprocess_exec(
                *self._cmd("wg-quick", "save", self._interface),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(proc.communicate(), timeout=10.0)
        except (FileNotFoundError, asyncio.TimeoutError) as exc:
            log.error("wireguard.save_config.error", error=str(exc))

    # ── Config template ───────────────────────────────────────────────────

    def generate_server_config_template(self) -> str:
        """
        Return a WireGuard server config template string.

        This method NEVER writes to disk — it only returns the template text
        for the caller to review before any write operation.
        """
        return textwrap.dedent(
            f"""\
            # PrivateNet - WireGuard Server Configuration Template
            # Generated by PrivateNet {settings.VERSION}
            # WARNING: Replace <SERVER_PRIVATE_KEY> with your actual private key.
            #          Never commit private keys to version control.

            [Interface]
            Address    = {settings.SERVER_IP}/24
            ListenPort = 51820
            PrivateKey = <SERVER_PRIVATE_KEY>

            # Optional: enable NAT for internet access through the VPN
            # PostUp   = iptables -A FORWARD -i {settings.WG_INTERFACE} -j ACCEPT; \\
            #            iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
            # PostDown = iptables -D FORWARD -i {settings.WG_INTERFACE} -j ACCEPT; \\
            #            iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

            # Peers are added dynamically by PrivateNet.
            # [Peer]
            # PublicKey  = <CLIENT_PUBLIC_KEY>
            # AllowedIPs = 10.8.0.2/32
            """
        )


# Module-level singleton
wireguard_service = WireGuardService()
