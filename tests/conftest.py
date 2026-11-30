"""
Pytest configuration and shared fixtures for PrivateNet tests.
"""

import asyncio
import os
import sys
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Ensure backend directory is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Force test configuration
os.environ["DEV_MODE"] = "True"
os.environ["SECRET_KEY"] = "test-secret-key-32-chars-long-test-pass"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_privatenet.db"

from app.authentication import create_access_token, hash_password
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import User

# Test DB engine
test_engine = create_async_engine(
    "sqlite+aiosqlite:///./test_privatenet.db",
    echo=False,
    connect_args={"check_same_thread": False},
)
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_test_db():
    """Initialise test database schema before test and clean up afterwards."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    if os.path.exists("./test_privatenet.db"):
        try:
            os.remove("./test_privatenet.db")
        except OSError:
            pass


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest_asyncio.fixture
async def admin_user() -> User:
    async with TestSessionLocal() as session:
        user = User(
            username="testadmin",
            hashed_password=hash_password("adminpass123"),
            is_active=True,
            is_admin=True,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


@pytest_asyncio.fixture
async def normal_user() -> User:
    async with TestSessionLocal() as session:
        user = User(
            username="testuser",
            hashed_password=hash_password("userpass123"),
            is_active=True,
            is_admin=False,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


@pytest.fixture
def admin_headers(admin_user: User) -> dict:
    token = create_access_token({"sub": admin_user.username, "is_admin": True})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def user_headers(normal_user: User) -> dict:
    token = create_access_token({"sub": normal_user.username, "is_admin": False})
    return {"Authorization": f"Bearer {token}"}
