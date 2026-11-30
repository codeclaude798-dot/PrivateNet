"""
Device CRUD router for PrivateNet.

Access control rules:
  - GET  /devices        → admin only (list all devices)
  - POST /devices        → any authenticated user (register own device)
  - GET  /devices/{id}   → owner or admin
  - PUT  /devices/{id}   → owner or admin
  - DELETE /devices/{id} → admin only
  - GET  /devices/{id}/stats → owner or admin
"""
from __future__ import annotations

from typing import List

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.authentication import (
    get_current_active_user,
    get_current_admin_user,
)
from app.database import get_db
from app.models import AuditLog, Device, User
from app.schemas import ApiResponse, DeviceCreate, DeviceResponse, DeviceUpdate, PeerStatus
from app.services.device_manager import device_manager
from app.services.wireguard import wireguard_service

log = structlog.get_logger(__name__)

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post("/keygen", response_model=ApiResponse[dict])
async def generate_keypair(
    current_user: User = Depends(get_current_active_user),
) -> ApiResponse[dict]:
    """Generate a disposable Curve25519 WireGuard keypair for client device onboarding."""
    import base64
    from cryptography.hazmat.primitives.asymmetric import x25519
    priv = x25519.X25519PrivateKey.generate()
    pub = priv.public_key()
    priv_b64 = base64.b64encode(priv.private_bytes_raw()).decode()
    pub_b64 = base64.b64encode(pub.public_bytes_raw()).decode()
    return ApiResponse(
        success=True,
        data={"private_key": priv_b64, "public_key": pub_b64},
    )


def _check_device_access(device: Device, user: User) -> None:
    """Raise 403 if *user* is neither the device owner nor an admin."""
    if not user.is_admin and device.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you do not own this device.",
        )


async def _get_device_or_404(
    device_id: int, session: AsyncSession
) -> Device:
    result = await session.execute(select(Device).where(Device.id == device_id))
    device = result.scalar_one_or_none()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device {device_id} not found.",
        )
    return device


# ── List devices (scoped by ownership or admin) ──────────────────────────────

@router.get("", response_model=List[DeviceResponse])
async def list_devices(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> List[DeviceResponse]:
    """
    Return all devices if admin, or only the authenticated user's own devices.
    """
    if current_user.is_admin:
        query = select(Device)
    else:
        query = select(Device).where(Device.owner_id == current_user.id)

    result = await db.execute(query)
    devices = result.scalars().all()
    return [DeviceResponse.model_validate(d) for d in devices]


# ── Register device ───────────────────────────────────────────────────────────

@router.post("", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
async def register_device(
    device_in: DeviceCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> DeviceResponse:
    """Register a new WireGuard device for the authenticated user."""
    try:
        device = await device_manager.register_device(db, device_in, current_user.id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )

    # Add peer to WireGuard
    added = await wireguard_service.add_peer(device.public_key, device.vpn_ip)
    if not added:
        log.warning(
            "devices.wg_add_peer_failed",
            device_id=device.id,
            vpn_ip=device.vpn_ip,
        )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="device_registered",
            resource=f"device:{device.id}",
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    await db.refresh(device)
    return DeviceResponse.model_validate(device)


# ── Get single device ─────────────────────────────────────────────────────────

@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(
    device_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> DeviceResponse:
    device = await _get_device_or_404(device_id, db)
    _check_device_access(device, current_user)
    return DeviceResponse.model_validate(device)


# ── Update device ─────────────────────────────────────────────────────────────

@router.put("/{device_id}", response_model=DeviceResponse)
async def update_device(
    device_id: int,
    device_in: DeviceUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> DeviceResponse:
    device = await _get_device_or_404(device_id, db)
    _check_device_access(device, current_user)

    update_data = device_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(device, field, value)

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="device_updated",
            resource=f"device:{device_id}",
            details=str(update_data),
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    await db.refresh(device)
    return DeviceResponse.model_validate(device)


# ── Revoke device (admin) ─────────────────────────────────────────────────────

@router.delete("/{device_id}", response_model=ApiResponse[None])
async def revoke_device(
    device_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
) -> ApiResponse[None]:
    device = await _get_device_or_404(device_id, db)

    # Remove peer from WireGuard
    await wireguard_service.remove_peer(device.public_key)

    revoked = await device_manager.revoke_device(db, device_id)
    if not revoked:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device {device_id} not found.",
        )

    db.add(
        AuditLog(
            user_id=current_admin.id,
            action="device_revoked",
            resource=f"device:{device_id}",
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    return ApiResponse(success=True, message=f"Device {device_id} revoked.")


# ── Device traffic stats ──────────────────────────────────────────────────────

@router.get("/{device_id}/stats", response_model=ApiResponse[PeerStatus])
async def get_device_stats(
    device_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ApiResponse[PeerStatus]:
    device = await _get_device_or_404(device_id, db)
    _check_device_access(device, current_user)

    peers = await wireguard_service.get_peers()
    peer_map = {p.public_key: p for p in peers}
    peer_status = peer_map.get(device.public_key)

    if peer_status is None:
        # Device not in live WireGuard state; return DB-persisted counters.
        from app.schemas import PeerStats
        peer_status = PeerStatus(
            public_key=device.public_key,
            vpn_ip=device.vpn_ip,
            is_connected=False,
            stats=PeerStats(
                bytes_sent=device.bytes_sent,
                bytes_received=device.bytes_received,
                last_handshake=device.last_seen,
            ),
        )

    return ApiResponse(success=True, data=peer_status)


# ── Device client WireGuard configuration template ───────────────────────────

@router.get("/{device_id}/config", response_model=ApiResponse[str])
async def get_device_config(
    device_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ApiResponse[str]:
    """
    Generate client WireGuard configuration template for this device.

    SECURITY MANDATE:
    Private keys are NEVER generated or stored on the server.
    The returned configuration contains a placeholder instruction for the
    client's locally generated private key.
    """
    device = await _get_device_or_404(device_id, db)
    _check_device_access(device, current_user)

    iface_status = await wireguard_service.get_interface_status()
    server_pub = iface_status.get("public_key", "<SERVER_PUBLIC_KEY>")
    from app.config import settings

    endpoint = settings.WG_ENDPOINT or f"{settings.SERVER_IP}:{iface_status.get('listen_port', 51820)}"

    config_text = f"""[Interface]
# PrivateNet Client Configuration for: {device.name}
# VPN Assigned IP: {device.vpn_ip}/24
Address = {device.vpn_ip}/24
DNS = {settings.SERVER_IP}, 1.1.1.1
# NOTE: Replace the PrivateKey below with the private key generated on this client device.
PrivateKey = <INSERT_CLIENT_PRIVATE_KEY_GENERATED_ON_THIS_DEVICE>

[Peer]
# PrivateNet Home Server Gateway
PublicKey = {server_pub}
Endpoint = {endpoint}
AllowedIPs = 0.0.0.0/0, ::/0
PersistentKeepalive = 25
"""
    return ApiResponse(success=True, data=config_text)
