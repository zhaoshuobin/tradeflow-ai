from collections.abc import AsyncGenerator
import json
from typing import Any

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete

from app.core.database import AsyncSessionLocal, engine
from app.core.security import create_access_token
from app.main import app
from app.models.inquiry import Inquiry
from app.services import agent_engine

AUTH_HEADERS = {"Authorization": f"Bearer {create_access_token('demo_user')}"}


def _parse_sse_stream(raw_text: str) -> list[tuple[str, Any]]:
    events: list[tuple[str, Any]] = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = ""
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_lines.append(line.split(":", 1)[1].strip())
        if event_name:
            events.append((event_name, json.loads("\n".join(data_lines))))
    return events


@pytest.fixture(autouse=True)
async def cleanup_test_inquiries() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(Inquiry).where(Inquiry.raw_email.like("%TEST_SSE_MARKER%"))
        )
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_analyze_inquiry_sse_stream_and_quote_patch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(agent_engine, "is_llm_configured", lambda: False)

    raw_email = (
        "Subject: TEST_SSE_MARKER RFQ 500 pcs 50W IP66 floodlight FOB Shenzhen\n\n"
        "Hi team, please quote 500 pcs 50W waterproof LED floodlight FOB Shenzhen."
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        resp = await client.post(
            "/api/v1/inquiries/analyze",
            json={"raw_email": raw_email, "tone": "formal"},
        )
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]

        events = _parse_sse_stream(resp.text)
        event_names = [e[0] for e in events]
        assert "intent" in event_names
        assert "tool_call" in event_names
        assert "tool_result" in event_names
        assert "quote_draft" in event_names
        assert "text_delta" in event_names
        assert event_names[-1] == "done"

        intent_data = next(data for name, data in events if name == "intent")
        quote_data = next(data for name, data in events if name == "quote_draft")
        inquiry_id = intent_data["inquiry_id"]
        quote_id = quote_data["quote_id"]

        # 500 * 10.20 + 350.00 FOB = 5450.00
        assert quote_data["total_amount"] == 5450.00
        assert quote_data["items"][0]["sku"] == "LED-WP-50W"

        # Verify inquiry persisted and status moved to quoted
        inq_resp = await client.get(f"/api/v1/inquiries/{inquiry_id}")
        assert inq_resp.status_code == 200
        inq_json = inq_resp.json()
        assert inq_json["status"] == "quoted"
        assert inq_json["latest_quote"]["id"] == quote_id

        # Salesperson tweaks qty -> 600, unit_price -> 10.00, extra_fee -> 200.00
        patch_quote_resp = await client.patch(
            f"/api/v1/quotes/{quote_id}",
            json={
                "extra_fee": 200.00,
                "items": [{"sku": "LED-WP-50W", "qty": 600, "unit_price": 10.00}],
            },
        )
        assert patch_quote_resp.status_code == 200
        patched_quote = patch_quote_resp.json()
        assert float(patched_quote["total_amount"]) == 6200.00
        assert patched_quote["items"][0]["cartons"] == 30

        # Update inquiry status to following
        patch_inq_resp = await client.patch(
            f"/api/v1/inquiries/{inquiry_id}",
            json={"status": "following", "customer_name": "Test Buyer"},
        )
        assert patch_inq_resp.status_code == 200
        assert patch_inq_resp.json()["status"] == "following"
        assert patch_inq_resp.json()["customer_name"] == "Test Buyer"


def test_is_llm_configured_override() -> None:
    assert agent_engine.is_llm_configured("sk-override-test") is True
    assert agent_engine.is_llm_configured("") is False
    assert agent_engine.is_llm_configured("sk-your-deepseek-api-key") is False


@pytest.mark.asyncio
async def test_analyze_byok_rejects_untrusted_base_url() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        resp = await client.post(
            "/api/v1/inquiries/analyze",
            headers={
                "X-LLM-API-Key": "sk-test-dummy",
                "X-LLM-Base-Url": "http://127.0.0.1:8000/v1",
            },
            json={"raw_email": "TEST_SSE_MARKER untrusted base url", "tone": "formal"},
        )
        assert resp.status_code == 400
        assert "Unsupported X-LLM-Base-Url" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_analyze_byok_forwards_ephemeral_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    async def fake_stream(**kwargs: Any) -> AsyncGenerator[str, None]:
        captured.update(kwargs)
        yield agent_engine.format_sse("done", {"token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "latency_ms": 1}})

    from app.api.v1 import inquiries as inquiries_api

    monkeypatch.setattr(inquiries_api, "analyze_inquiry_stream", fake_stream)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        resp = await client.post(
            "/api/v1/inquiries/analyze",
            headers={
                "X-LLM-API-Key": "sk-ephemeral-123",
                "X-LLM-Base-Url": "https://api.deepseek.com/v1",
                "X-LLM-Model": "deepseek-chat",
            },
            json={"raw_email": "TEST_SSE_MARKER forward headers", "tone": "formal"},
        )
        assert resp.status_code == 200
        assert captured["llm_api_key_override"] == "sk-ephemeral-123"
        assert captured["llm_base_url_override"] == "https://api.deepseek.com/v1"
        assert captured["llm_model_override"] == "deepseek-chat"
