"""
PrivateNet backend configuration.

All settings are read from environment variables with sane development defaults.
In production, every secret must be explicitly provided via environment variables.
"""
from __future__ import annotations

import uuid
from typing import List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    APP_NAME: str = "PrivateNet"
    VERSION: str = "1.0.0"
    API_VERSION: str = "v1"
    DEV_MODE: bool = True
    LOG_LEVEL: str = "INFO"

    # ── Security ─────────────────────────────────────────────────────────────
    SECRET_KEY: str = str(uuid.uuid4())  # randomised per process in dev
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ADMIN_PASSWORD: str = "changeme"

    # ── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./privatenet.db"

    # ── WireGuard ────────────────────────────────────────────────────────────
    WG_INTERFACE: str = "wg0"
    WG_CONFIG_PATH: str = "/etc/wireguard/wg0.conf"
    WG_ENDPOINT: str = ""   # empty → not configured
    VPN_SUBNET: str = "10.8.0.0/24"
    SERVER_IP: str = "10.8.0.1"

    # ── CORS ─────────────────────────────────────────────────────────────────
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors(cls, v: object) -> List[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v  # type: ignore[return-value]

    @field_validator("LOG_LEVEL")
    @classmethod
    def _normalise_log_level(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        if not self.DEV_MODE:
            if self.ADMIN_PASSWORD == "changeme":
                raise ValueError("In production (DEV_MODE=False), ADMIN_PASSWORD must be changed from 'changeme'.")
            if len(self.SECRET_KEY) < 32:
                raise ValueError("In production (DEV_MODE=False), SECRET_KEY must be explicitly set and >= 32 characters.")
        return self


settings = Settings()
