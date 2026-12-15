from collections.abc import AsyncGenerator

from httpx import ASGITransport, AsyncClient
import pytest

from app.core.database import engine
from app.core.security import create_access_token
from app.main import app

AUTH_HEADERS = {"Authorization": f"Bearer {create_access_token('demo_user')}"}


@pytest.fixture(autouse=True)
async def dispose_engine_after_test() -> AsyncGenerator[None, None]:
    yield
    await engine.dispose()


@pytest.mark.asyncio
async def test_dashboard_stats_endpoint() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        resp = await client.get("/api/v1/dashboard/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_inquiries"] >= 3
        assert "pending" in data["status_counts"]
        assert "quoted" in data["status_counts"]
        assert "following" in data["status_counts"]
        assert "won" in data["status_counts"]
        assert data["total_tokens"] == data["total_prompt_tokens"] + data["total_completion_tokens"]
        assert data["estimated_cost_cny"] >= 0
