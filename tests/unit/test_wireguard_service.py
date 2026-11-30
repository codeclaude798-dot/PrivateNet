"""
Unit tests for WireGuardService abstraction.
"""

import pytest
from app.services.wireguard import WireGuardService
from app.schemas import PeerStatus

VALID_KEY = "aBcd+efgh1234567890/ABCDEF+1234567890123456="


@pytest.fixture
def wg_service() -> WireGuardService:
    service = WireGuardService()
    service._dev_mode = True
    return service


@pytest.mark.asyncio
async def test_get_interface_status_dev_mode(wg_service: WireGuardService):
    status = await wg_service.get_interface_status()
    assert status["is_up"] is True
    assert status["interface"] == "wg0"
    assert status["_mock"] is True
    assert "public_key" in status


@pytest.mark.asyncio
async def test_get_peers_dev_mode(wg_service: WireGuardService):
    peers = await wg_service.get_peers()
    assert isinstance(peers, list)
    assert len(peers) > 0
    assert isinstance(peers[0], PeerStatus)
    assert peers[0].vpn_ip.startswith("10.8.0.")


@pytest.mark.asyncio
async def test_add_peer_validation(wg_service: WireGuardService):
    success = await wg_service.add_peer(
        public_key=VALID_KEY,
        vpn_ip="10.8.0.5",
    )
    assert success is True


@pytest.mark.asyncio
async def test_remove_peer_validation(wg_service: WireGuardService):
    success = await wg_service.remove_peer(VALID_KEY)
    assert success is True


def test_generate_server_config_template(wg_service: WireGuardService):
    template = wg_service.generate_server_config_template()
    assert "[Interface]" in template
    assert "PrivateKey = <SERVER_PRIVATE_KEY>" in template
    assert "ListenPort = 51820" in template
    assert "10.8.0.1/24" in template


def test_cmd_builder_returns_list(wg_service: WireGuardService):
    cmd = wg_service._cmd("wg", "show", "wg0")
    assert isinstance(cmd, list)
    assert "wg" in cmd
    assert "show" in cmd
    assert "wg0" in cmd
