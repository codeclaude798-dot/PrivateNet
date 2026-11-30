"""
Pydantic v2 request / response schemas for PrivateNet.
"""
from __future__ import annotations

import base64
import re
from datetime import datetime
from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")

# ── Token / Auth ─────────────────────────────────────────────────────────────


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: Optional[str] = None
    jti: Optional[str] = None


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


# ── User ─────────────────────────────────────────────────────────────────────

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_\-]{3,32}$")


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8, max_length=128)
    is_admin: bool = False

    @field_validator("username")
    @classmethod
    def _validate_username(cls, v: str) -> str:
        if not _USERNAME_RE.match(v):
            raise ValueError(
                "Username must be 3-32 chars: letters, digits, underscores, hyphens."
            )
        return v


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    is_active: bool
    is_admin: bool
    created_at: datetime
    last_login: Optional[datetime] = None


# ── Device ────────────────────────────────────────────────────────────────────

_DEVICE_NAME_RE = re.compile(r"^[a-zA-Z0-9 _\-]{1,64}$")


def _validate_wg_public_key(key: str) -> str:
    """WireGuard public keys are 32-byte values encoded as base64 → 44 chars."""
    key = key.strip()
    if len(key) != 44:
        raise ValueError("WireGuard public key must be exactly 44 base64 characters.")
    try:
        decoded = base64.b64decode(key, validate=True)
    except Exception:
        raise ValueError("WireGuard public key is not valid base64.")
    if len(decoded) != 32:
        raise ValueError("WireGuard public key must decode to exactly 32 bytes.")
    return key


class DeviceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    public_key: str = Field(..., min_length=44, max_length=44)
    description: Optional[str] = Field(None, max_length=256)

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v: str) -> str:
        if not _DEVICE_NAME_RE.match(v):
            raise ValueError(
                "Device name may only contain letters, digits, spaces, hyphens, "
                "and underscores (1-64 chars)."
            )
        return v

    @field_validator("public_key")
    @classmethod
    def _validate_key(cls, v: str) -> str:
        return _validate_wg_public_key(v)


class DeviceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=64)
    description: Optional[str] = Field(None, max_length=256)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not _DEVICE_NAME_RE.match(v):
            raise ValueError(
                "Device name may only contain letters, digits, spaces, hyphens, "
                "and underscores (1-64 chars)."
            )
        return v


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    public_key: str
    vpn_ip: str
    owner_id: int
    is_active: bool
    description: Optional[str] = None
    created_at: datetime
    last_seen: Optional[datetime] = None
    bytes_sent: int
    bytes_received: int


# ── VPN / Peers ───────────────────────────────────────────────────────────────


class PeerStats(BaseModel):
    bytes_sent: int = 0
    bytes_received: int = 0
    last_handshake: Optional[datetime] = None


class PeerStatus(BaseModel):
    public_key: str
    vpn_ip: str
    is_connected: bool
    endpoint: Optional[str] = None
    stats: PeerStats = Field(default_factory=PeerStats)


class VpnStatus(BaseModel):
    interface: str
    is_up: bool
    endpoint: str
    vpn_subnet: str
    connected_peers: int
    server_ip: str
    listen_port: int
    dev_mode: bool


# ── System ────────────────────────────────────────────────────────────────────


class SystemInfo(BaseModel):
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    uptime_seconds: float
    load_average: List[float]


class TrafficStats(BaseModel):
    total_bytes_sent: int
    total_bytes_received: int
    active_peers: int
    timestamp: datetime


# ── Health ────────────────────────────────────────────────────────────────────


class HealthResponse(BaseModel):
    status: str
    version: str
    timestamp: datetime
    uptime_seconds: float


# ── Generic API envelope ──────────────────────────────────────────────────────


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    data: Optional[T] = None
    message: Optional[str] = None
    errors: Optional[List[str]] = None
