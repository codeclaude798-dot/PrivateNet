"""
Integration tests for PrivateNet FastAPI REST endpoints.
"""

import pytest
from httpx import AsyncClient

VALID_KEY = "aBcd+efgh1234567890/ABCDEF+1234567890123456="
VALID_KEY_2 = "zYxw+vuts0987654321/FEDCBA+0987654321098765="


@pytest.mark.asyncio
async def test_health_endpoint(async_client: AsyncClient):
    response = await async_client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert "timestamp" in data
    assert "uptime_seconds" in data


@pytest.mark.asyncio
async def test_auth_login_flow(async_client: AsyncClient, admin_user):
    # Form data login
    response = await async_client.post(
        "/api/auth/token",
        data={"username": "testadmin", "password": "adminpass123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_auth_login_invalid_password(async_client: AsyncClient, admin_user):
    response = await async_client.post(
        "/api/auth/token",
        data={"username": "testadmin", "password": "wrongpassword"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_endpoints_require_auth(async_client: AsyncClient):
    assert (await async_client.get("/api/devices")).status_code == 401
    assert (await async_client.get("/api/status")).status_code == 401
    assert (await async_client.get("/api/system")).status_code == 401
    assert (await async_client.get("/api/traffic")).status_code == 401


@pytest.mark.asyncio
async def test_status_endpoint(async_client: AsyncClient, user_headers: dict):
    response = await async_client.get("/api/status", headers=user_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["interface"] == "wg0"
    assert data["is_up"] is True
    assert data["dev_mode"] is True
    assert "connected_peers" in data


@pytest.mark.asyncio
async def test_system_endpoint(async_client: AsyncClient, user_headers: dict):
    response = await async_client.get("/api/system", headers=user_headers)
    assert response.status_code == 200
    data = response.json()
    assert "cpu_percent" in data
    assert "memory_percent" in data
    assert "disk_percent" in data
    assert "uptime_seconds" in data


@pytest.mark.asyncio
async def test_traffic_endpoint(async_client: AsyncClient, user_headers: dict):
    response = await async_client.get("/api/traffic", headers=user_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "total_bytes_sent" in data["data"]
    assert "total_bytes_received" in data["data"]
    assert "active_peers" in data["data"]


@pytest.mark.asyncio
async def test_device_crud_lifecycle(
    async_client: AsyncClient,
    admin_headers: dict,
    user_headers: dict,
):
    # 1. Register a device as regular user
    create_payload = {
        "name": "User-Workstation",
        "public_key": VALID_KEY,
        "description": "Primary desktop",
    }
    create_resp = await async_client.post(
        "/api/devices",
        json=create_payload,
        headers=user_headers,
    )
    assert create_resp.status_code == 201
    dev = create_resp.json()
    assert dev["name"] == "User-Workstation"
    assert dev["public_key"] == VALID_KEY
    assert dev["vpn_ip"].startswith("10.8.0.")
    device_id = dev["id"]

    # 2. Get device details by owner
    get_resp = await async_client.get(
        f"/api/devices/{device_id}",
        headers=user_headers,
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == device_id

    # 3. List devices as admin
    list_resp = await async_client.get(
        "/api/devices",
        headers=admin_headers,
    )
    assert list_resp.status_code == 200
    devices = list_resp.json()
    assert any(d["id"] == device_id for d in devices)

    # 4. Revoke/Delete device as admin
    del_resp = await async_client.delete(
        f"/api/devices/{device_id}",
        headers=admin_headers,
    )
    assert del_resp.status_code == 200

    # 5. Verify device is marked inactive (revoked)
    get_after_resp = await async_client.get(
        f"/api/devices/{device_id}",
        headers=admin_headers,
    )
    assert get_after_resp.status_code == 200
    assert get_after_resp.json()["is_active"] is False


@pytest.mark.asyncio
async def test_token_revocation_logout(async_client: AsyncClient, admin_user):
    # 1. Login to obtain access token
    resp = await async_client.post(
        "/api/auth/token",
        data={"username": "testadmin", "password": "adminpass123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Check token works on protected endpoint
    status_resp = await async_client.get("/api/status", headers=headers)
    assert status_resp.status_code == 200

    # 3. Call logout endpoint to revoke token
    logout_resp = await async_client.post("/api/auth/logout", headers=headers)
    assert logout_resp.status_code == 200

    # 4. Attempting to use the revoked token MUST fail with 401
    status_after_resp = await async_client.get("/api/status", headers=headers)
    assert status_after_resp.status_code == 401
    assert "revoked" in status_after_resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_password_change_flow(async_client: AsyncClient, normal_user):
    # 1. Login with initial password
    resp = await async_client.post(
        "/api/auth/token",
        data={"username": "testuser", "password": "userpass123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Try changing password with wrong current password (fails 400)
    bad_resp = await async_client.post(
        "/api/auth/change-password",
        json={"current_password": "wrongpassword", "new_password": "newsecretpassword123"},
        headers=headers,
    )
    assert bad_resp.status_code == 400

    # 3. Change password with correct current password (succeeds 200)
    good_resp = await async_client.post(
        "/api/auth/change-password",
        json={"current_password": "userpass123", "new_password": "newsecretpassword123"},
        headers=headers,
    )
    assert good_resp.status_code == 200

    # 4. Old password fails
    fail_login = await async_client.post(
        "/api/auth/token",
        data={"username": "testuser", "password": "userpass123"},
    )
    assert fail_login.status_code == 401

    # 5. New password succeeds
    ok_login = await async_client.post(
        "/api/auth/token",
        data={"username": "testuser", "password": "newsecretpassword123"},
    )
    assert ok_login.status_code == 200


@pytest.mark.asyncio
async def test_device_config_template_download(
    async_client: AsyncClient,
    user_headers: dict,
):
    # Register device
    dev_resp = await async_client.post(
        "/api/devices",
        json={"name": "Config-Test-Dev", "public_key": VALID_KEY_2},
        headers=user_headers,
    )
    assert dev_resp.status_code == 201
    dev_id = dev_resp.json()["id"]

    # Request client config
    cfg_resp = await async_client.get(
        f"/api/devices/{dev_id}/config",
        headers=user_headers,
    )
    assert cfg_resp.status_code == 200
    cfg_data = cfg_resp.json()["data"]

    # Verify zero private key exposure and placeholder present
    assert "[Interface]" in cfg_data
    assert "[Peer]" in cfg_data
    assert "PrivateKey = <INSERT_CLIENT_PRIVATE_KEY_GENERATED_ON_THIS_DEVICE>" in cfg_data
    assert "AllowedIPs = 0.0.0.0/0, ::/0" in cfg_data
    assert "10.8.0." in cfg_data


@pytest.mark.asyncio
async def test_user_scoping_device_visibility(
    async_client: AsyncClient,
    admin_headers: dict,
    user_headers: dict,
):
    # User registers a device
    await async_client.post(
        "/api/devices",
        json={"name": "User-Private-Device", "public_key": "xYzw+abcd1234567890/ABCD12+1234567890123456="},
        headers=user_headers,
    )

    # Admin registers an admin device
    await async_client.post(
        "/api/devices",
        json={"name": "Admin-Private-Device", "public_key": "qWer+tyui1234567890/ABCD34+1234567890123456="},
        headers=admin_headers,
    )

    # Regular user lists devices - should only see their own device
    user_list = await async_client.get("/api/devices", headers=user_headers)
    assert user_list.status_code == 200
    user_dev_names = [d["name"] for d in user_list.json()]
    assert "User-Private-Device" in user_dev_names
    assert "Admin-Private-Device" not in user_dev_names

    # Admin lists devices - sees both
    admin_list = await async_client.get("/api/devices", headers=admin_headers)
    assert admin_list.status_code == 200
    admin_dev_names = [d["name"] for d in admin_list.json()]
    assert "User-Private-Device" in admin_dev_names
    assert "Admin-Private-Device" in admin_dev_names
