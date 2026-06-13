from collections.abc import AsyncGenerator
from os import getenv

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app


TEST_DATABASE_URL = getenv("TEST_DATABASE_URL")

if TEST_DATABASE_URL is None:
    pytest.skip("Set TEST_DATABASE_URL to run database auth tests", allow_module_level=True)

engine = create_async_engine(
    TEST_DATABASE_URL,
)
TestingSessionLocal = async_sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestingSessionLocal() as db:
        yield db


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
async def reset_db() -> AsyncGenerator[None, None]:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield


@pytest.mark.anyio
async def test_register_login_me_refresh_logout_flow() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        register_response = await client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "strong-password", "full_name": "Test User"},
        )
        assert register_response.status_code == 201
        assert register_response.json()["email"] == "user@example.com"

        login_response = await client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "strong-password"},
        )
        assert login_response.status_code == 200
        tokens = login_response.json()

        me_response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert me_response.status_code == 200
        assert me_response.json()["email"] == "user@example.com"

        refresh_response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert refresh_response.status_code == 200
        refreshed_tokens = refresh_response.json()

        reused_refresh_response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert reused_refresh_response.status_code == 401

        logout_response = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": refreshed_tokens["refresh_token"]},
        )
        assert logout_response.status_code == 204

        refresh_after_logout_response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refreshed_tokens["refresh_token"]},
        )
        assert refresh_after_logout_response.status_code == 401
