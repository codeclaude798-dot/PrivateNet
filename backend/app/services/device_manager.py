"""
Device management service for PrivateNet.

Handles VPN IP allocation, public key validation, and device CRUD helpers.
"""
from __future__ import annotations

import base64
import ipaddress
from datetime import datetime, timezone
from typing import List, Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Device
from app.schemas import DeviceCreate

log = structlog.get_logger(__name__)


class DeviceManager:
    """Business-logic layer for WireGuard device lifecycle."""

    # ── IP allocation ──────────────────────────────────────────────────────

    def allocate_vpn_ip(self, subnet: str, existing_ips: List[str]) -> str:
        """
        Find the next available host IP in *subnet* not present in
        *existing_ips*.

        The first host (e.g. 10.8.0.1) is assumed to be the server and is
        always skipped.

        Raises:
            ValueError: if the subnet is exhausted.
        """
        network = ipaddress.IPv4Network(subnet, strict=False)
        used = set(existing_ips)
        hosts = network.hosts()
        next(hosts)  # skip the server IP (first host)

        for host in hosts:
            candidate = str(host)
            if candidate not in used:
                return candidate

        raise ValueError(f"VPN subnet {subnet} is fully allocated.")

    # ── Key validation ─────────────────────────────────────────────────────

    def validate_public_key(self, key: str) -> bool:
        """Return True if *key* is a valid WireGuard public key (32-byte base64)."""
        key = key.strip()
        if len(key) != 44:
            return False
        try:
            decoded = base64.b64decode(key, validate=True)
            return len(decoded) == 32
        except Exception:
            return False

    # ── CRUD helpers ───────────────────────────────────────────────────────

    async def register_device(
        self,
        session: AsyncSession,
        device_create: DeviceCreate,
        user_id: int,
    ) -> Device:
        """
        Persist a new device after allocating its VPN IP.

        Raises:
            ValueError: if the public key is already registered.
        """
        from app.config import settings  # avoid circular import

        # Validate key (belt-and-suspenders beyond schema-level check)
        if not self.validate_public_key(device_create.public_key):
            raise ValueError("Invalid WireGuard public key.")

        # Check key uniqueness
        existing = await session.execute(
            select(Device).where(Device.public_key == device_create.public_key)
        )
        if existing.scalar_one_or_none() is not None:
            raise ValueError("Public key is already registered.")

        # Collect currently allocated IPs
        all_ips_result = await session.execute(select(Device.vpn_ip))
        existing_ips = [row[0] for row in all_ips_result.fetchall()]

        vpn_ip = self.allocate_vpn_ip(settings.VPN_SUBNET, existing_ips)

        device = Device(
            name=device_create.name,
            public_key=device_create.public_key,
            vpn_ip=vpn_ip,
            owner_id=user_id,
            description=device_create.description,
        )
        session.add(device)
        await session.flush()  # populate device.id before returning
        log.info(
            "device_manager.device_registered",
            device_id=device.id,
            vpn_ip=vpn_ip,
            user_id=user_id,
        )
        return device

    async def revoke_device(
        self, session: AsyncSession, device_id: int
    ) -> bool:
        """
        Soft-delete a device by marking it inactive.

        Returns True if found and updated, False if not found.
        """
        result = await session.execute(
            select(Device).where(Device.id == device_id)
        )
        device: Optional[Device] = result.scalar_one_or_none()
        if device is None:
            return False
        device.is_active = False
        log.info("device_manager.device_revoked", device_id=device_id)
        return True

    async def update_device_stats(
        self,
        session: AsyncSession,
        public_key: str,
        bytes_sent: int,
        bytes_rx: int,
    ) -> None:
        """
        Update traffic counters for a device identified by its public key.

        No-op if the device is not found in the database.
        """
        result = await session.execute(
            select(Device).where(Device.public_key == public_key)
        )
        device: Optional[Device] = result.scalar_one_or_none()
        if device is None:
            log.warning(
                "device_manager.stats_update_not_found",
                public_key=public_key[:8] + "…",
            )
            return
        device.bytes_sent = bytes_sent
        device.bytes_received = bytes_rx
        device.last_seen = datetime.now(timezone.utc)


# Module-level singleton
device_manager = DeviceManager()
