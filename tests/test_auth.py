from collections.abc import AsyncGenerator
from os import getenv

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services import jobs as jobs_service


TEST_DATABASE_URL = getenv("TEST_DATABASE_URL")

if TEST_DATABASE_URL is None:
    pytest.skip("Set TEST_DATABASE_URL to run database auth tests", allow_module_level=True)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
async def reset_db() -> AsyncGenerator[None, None]:
    engine = create_async_engine(TEST_DATABASE_URL)
    testing_session_local = async_sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with testing_session_local() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()
    app.dependency_overrides.pop(get_db, None)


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


@pytest.mark.anyio
async def test_local_users_endpoint_requires_auth_and_lists_users() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        unauthorized_response = await client.get("/api/v1/users")
        assert unauthorized_response.status_code == 401

        await client.post(
            "/api/v1/auth/register",
            json={"email": "first@example.com", "password": "strong-password", "full_name": "First User"},
        )
        await client.post(
            "/api/v1/auth/register",
            json={"email": "second@example.com", "password": "strong-password", "full_name": "Second User"},
        )
        login_response = await client.post(
            "/api/v1/auth/login",
            json={"email": "first@example.com", "password": "strong-password"},
        )
        access_token = login_response.json()["access_token"]

        users_response = await client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert users_response.status_code == 200
        assert {user["email"] for user in users_response.json()} == {
            "first@example.com",
            "second@example.com",
        }


@pytest.mark.anyio
async def test_processing_jobs_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    published_events: list[tuple[str, dict[str, object]]] = []

    async def fake_publish_event(channel: str, payload: dict[str, object]) -> int:
        published_events.append((channel, payload))
        return 0

    monkeypatch.setattr(jobs_service, "publish_event", fake_publish_event)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/auth/register",
            json={"email": "jobs@example.com", "password": "strong-password", "full_name": "Jobs User"},
        )
        login_response = await client.post(
            "/api/v1/auth/login",
            json={"email": "jobs@example.com", "password": "strong-password"},
        )
        access_token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        create_response = await client.post(
            "/api/v1/jobs",
            json={"stage": "queued", "message": "Waiting"},
            headers=headers,
        )
        assert create_response.status_code == 201
        job = create_response.json()
        assert job["status"] == "queued"
        assert job["progress"] == 0

        list_response = await client.get("/api/v1/jobs", headers=headers)
        assert list_response.status_code == 200
        assert len(list_response.json()) == 1

        update_response = await client.patch(
            f"/api/v1/jobs/{job['id']}",
            json={
                "status": "running",
                "progress": 50,
                "stage": "entity_extraction",
                "message": "Extracting materials and properties",
                "error": None,
            },
            headers=headers,
        )
        assert update_response.status_code == 200
        updated_job = update_response.json()
        assert updated_job["status"] == "running"
        assert updated_job["progress"] == 50

        invalid_status_response = await client.patch(
            f"/api/v1/jobs/{job['id']}",
            json={
                "status": "unknown",
                "progress": 50,
                "stage": "entity_extraction",
                "message": "Invalid status",
                "error": None,
            },
            headers=headers,
        )
        assert invalid_status_response.status_code == 422

        get_response = await client.get(f"/api/v1/jobs/{job['id']}", headers=headers)
        assert get_response.status_code == 200
        assert get_response.json()["stage"] == "entity_extraction"

    assert [event[0] for event in published_events] == [f"job:{job['id']}", f"job:{job['id']}"]
    assert [event[1]["type"] for event in published_events] == ["update", "update"]


@pytest.mark.anyio
async def test_processing_jobs_are_scoped_to_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_publish_event(channel: str, payload: dict[str, object]) -> int:
        return 0

    monkeypatch.setattr(jobs_service, "publish_event", fake_publish_event)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/auth/register",
            json={"email": "owner@example.com", "password": "strong-password", "full_name": "Owner"},
        )
        await client.post(
            "/api/v1/auth/register",
            json={"email": "intruder@example.com", "password": "strong-password", "full_name": "Intruder"},
        )

        owner_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "strong-password"},
        )
        intruder_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "intruder@example.com", "password": "strong-password"},
        )
        owner_headers = {"Authorization": f"Bearer {owner_login.json()['access_token']}"}
        intruder_headers = {"Authorization": f"Bearer {intruder_login.json()['access_token']}"}

        create_response = await client.post(
            "/api/v1/jobs",
            json={"stage": "queued", "message": "Owner job"},
            headers=owner_headers,
        )
        assert create_response.status_code == 201
        job_id = create_response.json()["id"]

        intruder_list_response = await client.get("/api/v1/jobs", headers=intruder_headers)
        assert intruder_list_response.status_code == 200
        assert intruder_list_response.json() == []

        intruder_get_response = await client.get(f"/api/v1/jobs/{job_id}", headers=intruder_headers)
        assert intruder_get_response.status_code == 404

        intruder_update_response = await client.patch(
            f"/api/v1/jobs/{job_id}",
            json={
                "status": "running",
                "progress": 25,
                "stage": "pdf_parsing",
                "message": "Trying to update another user's job",
                "error": None,
            },
            headers=intruder_headers,
        )
        assert intruder_update_response.status_code == 404

        owner_get_response = await client.get(f"/api/v1/jobs/{job_id}", headers=owner_headers)
        assert owner_get_response.status_code == 200
        assert owner_get_response.json()["message"] == "Owner job"
