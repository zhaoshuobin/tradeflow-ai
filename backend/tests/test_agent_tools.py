from collections.abc import AsyncGenerator

import pytest
from sqlalchemy import delete

from app.core.database import AsyncSessionLocal, engine
from app.models.knowledge import KnowledgeDocument
from app.services import agent_tools, rag_service


@pytest.fixture(autouse=True)
async def dispose_engine_after_test() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(KnowledgeDocument).where(KnowledgeDocument.filename.like("TEST_TOOL_%"))
        )
        await session.commit()
    await engine.dispose()


def test_agent_tools_schema_structure() -> None:
    names = [tool["function"]["name"] for tool in agent_tools.AGENT_TOOLS_SCHEMA]
    assert names == ["search_products", "calculate_quote", "search_knowledge_base"]
    for tool in agent_tools.AGENT_TOOLS_SCHEMA:
        assert tool["type"] == "function"
        assert "parameters" in tool["function"]


@pytest.mark.asyncio
async def test_search_products_and_calculate_quote_tools() -> None:
    async with AsyncSessionLocal() as session:
        search_res = await agent_tools.execute_agent_tool(
            db=session,
            owner_id="demo_user",
            tool_name="search_products",
            raw_arguments={"query": "50W IP66 waterproof LED floodlight", "limit": 3},
        )
        assert search_res.ok is True
        assert search_res.output["found"] >= 1
        assert any(p["sku"] == "LED-WP-50W" for p in search_res.output["products"])

        quote_res = await agent_tools.execute_agent_tool(
            db=session,
            owner_id="demo_user",
            tool_name="calculate_quote",
            raw_arguments={
                "items": [
                    {"sku": "LED-WP-50W", "qty": 500},
                    {"sku": "LED-HB-150W", "qty": 200},
                ],
                "incoterm": "FOB",
                "destination_port": "Shenzhen",
            },
        )
        assert quote_res.ok is True
        assert quote_res.quote_calculation is not None
        assert quote_res.output["total_amount"] == 11750.00
        assert quote_res.output["total_cartons"] == 75
        assert quote_res.destination_port == "Shenzhen"


@pytest.mark.asyncio
async def test_tool_validation_and_friendly_errors() -> None:
    async with AsyncSessionLocal() as session:
        bad_json = await agent_tools.execute_agent_tool(
            db=session,
            owner_id="demo_user",
            tool_name="search_products",
            raw_arguments="{not valid json",
        )
        assert bad_json.ok is False
        assert "Invalid JSON" in bad_json.output["error"]

        bad_qty = await agent_tools.execute_agent_tool(
            db=session,
            owner_id="demo_user",
            tool_name="calculate_quote",
            raw_arguments={"items": [{"sku": "LED-WP-50W", "qty": 0}]},
        )
        assert bad_qty.ok is False
        assert "Validation error" in bad_qty.output["error"]

        unknown_sku = await agent_tools.execute_agent_tool(
            db=session,
            owner_id="demo_user",
            tool_name="calculate_quote",
            raw_arguments={"items": [{"sku": "NON-EXISTENT-999", "qty": 100}]},
        )
        assert unknown_sku.ok is False
        assert "Unknown SKU" in unknown_sku.output["error"]

        unknown_tool = await agent_tools.execute_agent_tool(
            db=session,
            owner_id="demo_user",
            tool_name="drop_database",
            raw_arguments={},
        )
        assert unknown_tool.ok is False
        assert "Unknown tool" in unknown_tool.output["error"]


@pytest.mark.asyncio
async def test_search_knowledge_base_tool_returns_citations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_embed_none(_arg: object) -> None:
        return None

    monkeypatch.setattr(rag_service, "embed_texts", fake_embed_none)
    monkeypatch.setattr(rag_service, "embed_text", fake_embed_none)

    async with AsyncSessionLocal() as session:
        doc = await rag_service.create_document_record(
            db=session,
            owner_id="demo_user",
            filename="TEST_TOOL_FAQ.md",
            file_type="md",
        )
        await rag_service.process_document_ingestion(
            document_id=doc.id,
            file_bytes=b"OEM silk-screen logo printing is supported for orders >= 100 units with 12 days lead time.",
            file_type="md",
        )

        kb_res = await agent_tools.execute_agent_tool(
            db=session,
            owner_id="demo_user",
            tool_name="search_knowledge_base",
            raw_arguments={"query": "OEM logo lead time", "top_k": 3},
        )
        assert kb_res.ok is True
        assert len(kb_res.citations) >= 1
        assert kb_res.citations[0]["doc_name"] == "TEST_TOOL_FAQ.md"
        assert kb_res.citations[0]["page_number"] == 1
