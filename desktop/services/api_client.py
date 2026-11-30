"""
Async API client for the PrivateNet backend.

Manages JWT authentication via keyring, retries with exponential backoff,
and typed error hierarchy. Never logs auth tokens.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Optional

import httpx
import keyring
import structlog

log = structlog.get_logger(__name__)

_KEYRING_SERVICE = "PrivateNet"
_KEYRING_TOKEN_KEY = "jwt_token"
_KEYRING_USERNAME_KEY = "username"
_MAX_RETRIES = 3
_BACKOFF_BASE = 0.5  # seconds


# ---------------------------------------------------------------------------
# Error hierarchy
# ---------------------------------------------------------------------------


class ApiError(Exception):
    """Generic API error (non-2xx response)."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"API error {status_code}: {detail}")


class AuthError(ApiError):
    """401/403 authentication / authorisation failure."""

    def __init__(self, detail: str = "Unauthorised") -> None:
        super().__init__(401, detail)


class ConnectionError(Exception):  # noqa: A001  (shadows builtin intentionally)
    """Transport-level connectivity failure."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Connection error: {reason}")


# ---------------------------------------------------------------------------
# API client
# ---------------------------------------------------------------------------


class ApiClient:
    """
    Async HTTP client for the PrivateNet REST API.

    Usage::

        async with ApiClient(base_url="https://vpn.example.com") as client:
            token = await client.login("alice", "s3cret")
            status = await client.get_vpn_status()
    """

    def __init__(self, base_url: str = "http://localhost:8000") -> None:
        self._base_url = base_url.rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    async def __aenter__(self) -> "ApiClient":
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(connect=5.0, read=30.0, write=10.0, pool=5.0),
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, *_: Any) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    # ------------------------------------------------------------------
    # Token helpers (keyring – never logged)
    # ------------------------------------------------------------------

    @staticmethod
    def store_token(token: str) -> None:
        """Persist JWT token in the OS credential store."""
        keyring.set_password(_KEYRING_SERVICE, _KEYRING_TOKEN_KEY, token)

    @staticmethod
    def load_token() -> Optional[str]:
        """Load JWT token from the OS credential store."""
        return keyring.get_password(_KEYRING_SERVICE, _KEYRING_TOKEN_KEY)

    @staticmethod
    def clear_token() -> None:
        """Remove stored JWT token."""
        try:
            keyring.delete_password(_KEYRING_SERVICE, _KEYRING_TOKEN_KEY)
        except keyring.errors.PasswordDeleteError:
            pass

    @staticmethod
    def store_username(username: str) -> None:
        keyring.set_password(_KEYRING_SERVICE, _KEYRING_USERNAME_KEY, username)

    @staticmethod
    def load_username() -> Optional[str]:
        return keyring.get_password(_KEYRING_SERVICE, _KEYRING_USERNAME_KEY)

    # ------------------------------------------------------------------
    # Internal request helper with retry / backoff
    # ------------------------------------------------------------------

    def _auth_headers(self) -> dict[str, str]:
        token = self.load_token()
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        authenticated: bool = True,
        **kwargs: Any,
    ) -> Any:
        if self._client is None:
            raise RuntimeError("ApiClient must be used as an async context manager.")

        headers: dict[str, str] = {}
        if authenticated:
            headers.update(self._auth_headers())

        last_exc: Exception = RuntimeError("No attempts made")
        for attempt in range(_MAX_RETRIES):
            try:
                response = await self._client.request(
                    method,
                    path,
                    headers=headers,
                    **kwargs,
                )
            except httpx.ConnectError as exc:
                last_exc = ConnectionError(str(exc))
                log.warning("connect_error", attempt=attempt, path=path)
            except httpx.TimeoutException as exc:
                last_exc = ConnectionError(f"timeout: {exc}")
                log.warning("timeout", attempt=attempt, path=path)
            else:
                if response.status_code == 401:
                    raise AuthError()
                if response.status_code == 403:
                    raise AuthError("Forbidden")
                if response.status_code >= 400:
                    try:
                        detail = response.json().get("detail", response.text)
                    except Exception:
                        detail = response.text
                    raise ApiError(response.status_code, detail)

                try:
                    return response.json()
                except Exception:
                    return response.text

            # Exponential backoff before retry
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(_BACKOFF_BASE * (2 ** attempt))

        raise last_exc

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def set_auth_token(self, token: str) -> None:
        """Store in-memory and in keyring."""
        self.store_token(token)

    async def health_check(self) -> dict[str, Any]:
        """GET /api/health – no authentication required."""
        return await self._request("GET", "/api/health", authenticated=False)

    async def login(self, username: str, password: str) -> str:
        """
        POST /api/auth/token – obtain JWT token using OAuth2 form-urlencoded.

        Stores the token in keyring automatically.
        Never logs the password or the returned token.
        """
        log.info("login_attempt", username=username)
        form_data = {"username": username, "password": password}
        data: dict[str, Any] = await self._request(
            "POST",
            "/api/auth/token",
            authenticated=False,
            data=form_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        token: str = data["access_token"]
        self.store_token(token)
        self.store_username(username)
        log.info("login_success", username=username)
        return token

    def login_sync(self, username: str, password: str) -> str:
        """Synchronous helper for Qt UI dialogs."""
        async def _run():
            async with self:
                return await self.login(username, password)
        return asyncio.run(_run())

    async def get_vpn_status(self) -> dict[str, Any]:
        """GET /api/status"""
        return await self._request("GET", "/api/status")

    def get_vpn_status_sync(self) -> dict[str, Any]:
        """Synchronous helper for Qt dashboard polling."""
        async def _run():
            async with self:
                return await self.get_vpn_status()
        return asyncio.run(_run())

    async def get_devices(self) -> list[dict[str, Any]]:
        """GET /api/devices"""
        return await self._request("GET", "/api/devices")

    def get_devices_sync(self) -> list[dict[str, Any]]:
        async def _run():
            async with self:
                return await self.get_devices()
        return asyncio.run(_run())

    async def create_device(
        self, name: str, public_key: str, description: Optional[str] = None
    ) -> dict[str, Any]:
        """POST /api/devices"""
        payload: dict[str, Any] = {"name": name, "public_key": public_key}
        if description:
            payload["description"] = description
        return await self._request("POST", "/api/devices", json=payload)

    async def delete_device(self, device_id: int) -> None:
        """DELETE /api/devices/{device_id}"""
        await self._request("DELETE", f"/api/devices/{device_id}")

    def delete_device_sync(self, device_id: int) -> None:
        async def _run():
            async with self:
                await self.delete_device(device_id)
        asyncio.run(_run())

    async def get_traffic(self) -> dict[str, Any]:
        """GET /api/traffic"""
        return await self._request("GET", "/api/traffic")

    async def get_system_info(self) -> dict[str, Any]:
        """GET /api/system"""
        return await self._request("GET", "/api/system")

    def get_system_info_sync(self) -> dict[str, Any]:
        async def _run():
            async with self:
                return await self.get_system_info()
        return asyncio.run(_run())
