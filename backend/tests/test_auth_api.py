from collections.abc import AsyncGenerator
import uuid

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete

from app.core.database import AsyncSessionLocal, engine
from app.main import app
from app.models.user import User


@pytest.fixture(autouse=True)
async def cleanup_test_users() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(delete(User).where(User.username.like("testuser_%")))
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_protected_endpoint_requires_jwt() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        unauth_resp = await client.get("/api/v1/products")
        assert unauth_resp.status_code == 401

        bad_token_resp = await client.get(
            "/api/v1/products",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        assert bad_token_resp.status_code == 401


@pytest.mark.asyncio
async def test_demo_login_and_me_endpoint() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        demo_resp = await client.post("/api/v1/auth/demo-login")
        assert demo_resp.status_code == 200
        data = demo_resp.json()
        assert data["token_type"] == "bearer"
        assert data["user"]["username"] == "demo_user"
        token = data["access_token"]

        me_resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me_resp.status_code == 200
        assert me_resp.json()["username"] == "demo_user"

        products_resp = await client.get(
            "/api/v1/products",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert products_resp.status_code == 200
        assert products_resp.json()["total"] >= 10


@pytest.mark.asyncio
async def test_register_login_and_tenant_isolation() -> None:
    suffix = uuid.uuid4().hex[:8]
    username = f"testuser_{suffix}"
    email = f"{username}@example.com"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reg_resp = await client.post(
            "/api/v1/auth/register",
            json={
                "username": username,
                "email": email,
                "password": "StrongPassword123",
                "full_name": "Alice Exporter",
            },
        )
        assert reg_resp.status_code == 201
        token = reg_resp.json()["access_token"]
        assert reg_resp.json()["user"]["username"] == username

        # Duplicate registration -> 409
        dup_resp = await client.post(
            "/api/v1/auth/register",
            json={
                "username": username,
                "email": email,
                "password": "StrongPassword123",
            },
        )
        assert dup_resp.status_code == 409

        # Wrong password -> 401
        wrong_resp = await client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": "wrong-password"},
        )
        assert wrong_resp.status_code == 401

        # Correct login by email -> 200
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"username": email, "password": "StrongPassword123"},
        )
        assert login_resp.status_code == 200

        # New user should NOT see demo_user's 10 seeded products (strict owner_id isolation)
        isolated_resp = await client.get(
            "/api/v1/products",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert isolated_resp.status_code == 200
        assert isolated_resp.json()["total"] == 0
