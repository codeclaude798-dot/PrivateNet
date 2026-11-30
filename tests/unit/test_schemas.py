"""
Unit tests for Pydantic v2 schemas in PrivateNet.
"""

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from app.schemas import (
    DeviceCreate,
    DeviceUpdate,
    UserCreate,
    SystemInfo,
    TrafficStats,
    HealthResponse,
    VpnStatus,
)

VALID_KEY = "aBcd+efgh1234567890/ABCDEF+1234567890123456="


def test_device_create_valid():
    dev = DeviceCreate(
        name="Office-Laptop",
        public_key=VALID_KEY,
        description="My office computer",
    )
    assert dev.name == "Office-Laptop"
    assert dev.public_key == VALID_KEY
    assert dev.description == "My office computer"


def test_device_create_invalid_name():
    with pytest.raises(ValidationError):
        DeviceCreate(
            name="Invalid@Name#Bad!",
            public_key=VALID_KEY,
        )


def test_device_create_invalid_key_length():
    with pytest.raises(ValidationError):
        DeviceCreate(
            name="Valid-Name",
            public_key="tooshort",
        )


def test_device_create_invalid_key_base64():
    with pytest.raises(ValidationError):
        DeviceCreate(
            name="Valid-Name",
            public_key="aBcd!efgh1234567890?ABCDEF+1234567890123456=",
        )


def test_user_create_valid():
    user = UserCreate(username="admin_user", password="securepassword123")
    assert user.username == "admin_user"
    assert user.password == "securepassword123"
    assert user.is_admin is False


def test_user_create_invalid_username():
    with pytest.raises(ValidationError):
        UserCreate(username="sh", password="securepassword123")  # too short (<3)

    with pytest.raises(ValidationError):
        UserCreate(username="user@name.com", password="securepassword123")  # invalid chars


def test_system_info_valid():
    info = SystemInfo(
        cpu_percent=12.5,
        memory_percent=45.2,
        disk_percent=60.0,
        uptime_seconds=3600.0,
        load_average=[0.5, 0.4, 0.3],
    )
    assert info.cpu_percent == 12.5
    assert len(info.load_average) == 3


def test_traffic_stats_valid():
    ts = TrafficStats(
        total_bytes_sent=1024,
        total_bytes_received=2048,
        active_peers=3,
        timestamp=datetime.now(timezone.utc),
    )
    assert ts.total_bytes_sent == 1024
    assert ts.active_peers == 3


def test_vpn_status_valid():
    vpn = VpnStatus(
        interface="wg0",
        is_up=True,
        endpoint="vpn.example.com:51820",
        vpn_subnet="10.8.0.0/24",
        connected_peers=2,
        server_ip="10.8.0.1",
        listen_port=51820,
        dev_mode=True,
    )
    assert vpn.interface == "wg0"
    assert vpn.is_up is True
    assert vpn.dev_mode is True


def test_password_change_request_validation():
    from app.schemas import PasswordChangeRequest

    req = PasswordChangeRequest(current_password="oldpass", new_password="newsecurepassword123")
    assert req.current_password == "oldpass"
    assert req.new_password == "newsecurepassword123"

    with pytest.raises(ValidationError):
        PasswordChangeRequest(current_password="oldpass", new_password="short")  # min 8 chars


def test_settings_production_validation():
    from app.config import Settings

    # In dev mode, defaults are allowed
    dev_settings = Settings(DEV_MODE=True, ADMIN_PASSWORD="changeme")
    assert dev_settings.DEV_MODE is True

    # In prod mode, default password must raise ValueError
    with pytest.raises(ValidationError, match="ADMIN_PASSWORD"):
        Settings(DEV_MODE=False, ADMIN_PASSWORD="changeme", SECRET_KEY="a"*32)

    # In prod mode, short secret key must raise ValueError
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(DEV_MODE=False, ADMIN_PASSWORD="strongpassword123", SECRET_KEY="short")

    # In prod mode with strong settings, success
    prod_settings = Settings(
        DEV_MODE=False,
        ADMIN_PASSWORD="strongpassword123",
        SECRET_KEY="super-secret-key-that-is-at-least-32-chars-long",
    )
    assert prod_settings.DEV_MODE is False
