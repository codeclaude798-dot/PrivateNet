"""
VPN status and system information routers for PrivateNet.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.authentication import get_current_active_user
from app.config import settings
from app.models import User
from app.schemas import SystemInfo, VpnStatus
from app.services.monitoring import monitoring_service
from app.services.wireguard import wireguard_service

router = APIRouter(tags=["status"])


@router.get("/status", response_model=VpnStatus)
async def get_vpn_status(
    _current_user: User = Depends(get_current_active_user),
) -> VpnStatus:
    """
    Return the current WireGuard interface status.

    Fields derived from the live interface when WireGuard is installed;
    mock data is returned in DEV_MODE.
    """
    iface_status = await wireguard_service.get_interface_status()
    peers = await wireguard_service.get_peers()

    connected = sum(1 for p in peers if p.is_connected)

    return VpnStatus(
        interface=settings.WG_INTERFACE,
        is_up=iface_status.get("is_up", False),
        endpoint=settings.WG_ENDPOINT or "not configured",
        vpn_subnet=settings.VPN_SUBNET,
        connected_peers=connected,
        server_ip=settings.SERVER_IP,
        listen_port=iface_status.get("listen_port", 51820),
        dev_mode=settings.DEV_MODE,
    )


@router.get("/system", response_model=SystemInfo)
async def get_system_info(
    _current_user: User = Depends(get_current_active_user),
) -> SystemInfo:
    """Return current system resource usage (CPU, memory, disk, load)."""
    return monitoring_service.collect_system_metrics()
