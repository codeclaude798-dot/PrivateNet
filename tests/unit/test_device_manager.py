"""
Unit tests for DeviceManager service.
"""

import pytest
from app.services.device_manager import DeviceManager


@pytest.fixture
def manager() -> DeviceManager:
    return DeviceManager()


def test_allocate_vpn_ip_basic(manager: DeviceManager):
    subnet = "10.8.0.0/24"
    existing_ips = []
    ip = manager.allocate_vpn_ip(subnet, existing_ips)
    # 10.8.0.1 is gateway, so first client IP is 10.8.0.2
    assert ip == "10.8.0.2"


def test_allocate_vpn_ip_avoids_existing(manager: DeviceManager):
    subnet = "10.8.0.0/24"
    existing_ips = ["10.8.0.2", "10.8.0.3", "10.8.0.4"]
    ip = manager.allocate_vpn_ip(subnet, existing_ips)
    assert ip == "10.8.0.5"


def test_allocate_vpn_ip_exhaustion(manager: DeviceManager):
    # A tiny /30 subnet has 4 IPs: network .0, .1 server, .2 client, .3 broadcast
    subnet = "10.8.0.0/30"
    existing_ips = ["10.8.0.2"]
    with pytest.raises(ValueError, match="fully allocated"):
        manager.allocate_vpn_ip(subnet, existing_ips)


def test_validate_public_key_valid(manager: DeviceManager):
    # WireGuard public key is 32 raw bytes base64-encoded = 44 characters ending with '=' or alphanumeric
    valid_key = "aBcd+efgh1234567890/ABCDEF+1234567890123456="
    assert len(valid_key) == 44
    assert manager.validate_public_key(valid_key) is True


def test_validate_public_key_too_short(manager: DeviceManager):
    assert manager.validate_public_key("shortkey") is False


def test_validate_public_key_invalid_base64(manager: DeviceManager):
    invalid_key = "aBcd!efgh1234567890?ABCDEF+1234567890123456="  # contains '!' and '?'
    assert manager.validate_public_key(invalid_key) is False


def test_validate_public_key_wrong_byte_length(manager: DeviceManager):
    # Valid base64 44 chars that decodes to != 32 bytes (e.g. if padded differently or corrupt)
    import base64
    # 33 bytes base64 encoded
    b33 = base64.b64encode(b"a" * 33).decode("ascii")
    assert manager.validate_public_key(b33) is False
