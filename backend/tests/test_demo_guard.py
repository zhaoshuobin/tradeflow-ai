from collections.abc import AsyncGenerator

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import select

from app.api.v1 import inquiries as inquiries_api
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.demo_guard import (
    DEMO_OWNER_ID,
    PROTECTED_DEMO_DOCS,
    PROTECTED_DEMO_SKUS,
    demo_analyze_limiter,
    enforce_demo_analyze_rate_limit,
)
from app.core.security import create_access_token
from app.main import app
from app.models.knowledge import KnowledgeDocument
from app.models.product import Product
from app.services import agent_engine

DEMO_HEADERS = {"Authorization": f"Bearer {create_access_token(DEMO_OWNER_ID)}"}


@pytest.fixture(autouse=True)
async def reset_demo_limiter() -> AsyncGenerator[None, None]:
    demo_analyze_limiter.reset()
    yield
    demo_analyze_limiter.reset()
    await engine.dispose()


def test_demo_rate_limiter_enforces_limit_and_isolates_buckets() -> None:
    # Non-demo users are never rate-limited by demo guard
    for _ in range(5):
        enforce_demo_analyze_rate_limit("alice", has_byok=False, server_limit=2, byok_limit=3)

    # Demo server-key bucket allows 2 requests, blocks 3rd with 429
    enforce_demo_analyze_rate_limit(DEMO_OWNER_ID, has_byok=False, server_limit=2, byok_limit=3)
    enforce_demo_analyze_rate_limit(DEMO_OWNER_ID, has_byok=False, server_limit=2, byok_limit=3)
    with pytest.raises(Exception) as exc_info:
        enforce_demo_analyze_rate_limit(DEMO_OWNER_ID, has_byok=False, server_limit=2, byok_limit=3)
    assert getattr(exc_info.value, "status_code", None) == 429

    # BYOK bucket is separate and still allowed
    enforce_demo_analyze_rate_limit(DEMO_OWNER_ID, has_byok=True, server_limit=2, byok_limit=3)


@pytest.mark.asyncio
async def test_analyze_endpoint_returns_429_when_demo_limit_exceeded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_stream(**_kwargs: object) -> AsyncGenerator[str, None]:
        yield agent_engine.format_sse(
            "done",
            {"token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "latency_ms": 1}},
        )

    monkeypatch.setattr(inquiries_api, "analyze_inquiry_stream", fake_stream)
    monkeypatch.setattr(settings, "demo_analyze_rate_limit_per_hour", 2)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=DEMO_HEADERS) as client:
        for _ in range(2):
            ok_resp = await client.post(
                "/api/v1/inquiries/analyze",
                json={"raw_email": "Rate limit probe", "tone": "formal"},
            )
            assert ok_resp.status_code == 200

        blocked_resp = await client.post(
            "/api/v1/inquiries/analyze",
            json={"raw_email": "Rate limit probe 3", "tone": "formal"},
        )
        assert blocked_resp.status_code == 429
        assert "Retry-After" in blocked_resp.headers


@pytest.mark.asyncio
async def test_demo_user_cannot_delete_seeded_product() -> None:
    async with AsyncSessionLocal() as session:
        seeded_product = await session.scalar(
            select(Product).where(
                Product.owner_id == DEMO_OWNER_ID,
                Product.sku.in_(PROTECTED_DEMO_SKUS),
            )
        )
    assert seeded_product is not None, "Expected seeded demo product to exist"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=DEMO_HEADERS) as client:
        resp = await client.delete(f"/api/v1/products/{seeded_product.id}")
        assert resp.status_code == 403
        assert "protected from deletion" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_demo_user_cannot_delete_seeded_knowledge_doc() -> None:
    async with AsyncSessionLocal() as session:
        seeded_doc = await session.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.owner_id == DEMO_OWNER_ID,
                KnowledgeDocument.filename.in_(PROTECTED_DEMO_DOCS),
            )
        )
    assert seeded_doc is not None, "Expected seeded demo knowledge document to exist"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=DEMO_HEADERS) as client:
        resp = await client.delete(f"/api/v1/knowledge/{seeded_doc.id}")
        assert resp.status_code == 403
        assert "protected from deletion" in resp.json()["detail"]
