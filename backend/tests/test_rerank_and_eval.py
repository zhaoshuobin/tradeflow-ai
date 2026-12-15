from collections.abc import AsyncGenerator

import pytest
from sqlalchemy import delete, text

from app.core.database import AsyncSessionLocal, engine
from app.models.knowledge import KnowledgeDocument
from app.services import rag_service
from app.services.rerank_service import RerankResult
from evals.run_eval import load_dataset, run_evaluation


@pytest.fixture(autouse=True)
async def cleanup_rerank_test_data() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(KnowledgeDocument).where(KnowledgeDocument.filename.like("TEST_RERANK_%"))
        )
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_pgvector_hnsw_indexes_exist() -> None:
    async with AsyncSessionLocal() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT indexname, indexdef FROM pg_indexes "
                    "WHERE schemaname = 'public' AND indexname LIKE '%_embedding_hnsw'"
                )
            )
        ).fetchall()
    index_names = {row[0] for row in rows}
    assert "ix_knowledge_chunks_embedding_hnsw" in index_names
    assert "ix_products_embedding_hnsw" in index_names
    for _, indexdef in rows:
        assert "hnsw" in indexdef.lower()
        assert "vector_cosine_ops" in indexdef.lower()


@pytest.mark.asyncio
async def test_hybrid_search_applies_cross_encoder_rerank(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_embed_none(_arg: object) -> None:
        return None

    # Force cross-encoder rerank to promote the second candidate to #1
    async def fake_rerank(
        query: str,
        documents: list[str],
        top_n: int = 5,
    ) -> list[RerankResult]:
        assert query
        assert len(documents) >= 2
        return [
            RerankResult(index=1, relevance_score=0.9821),
            RerankResult(index=0, relevance_score=0.4120),
        ][:top_n]

    monkeypatch.setattr(rag_service, "embed_texts", fake_embed_none)
    monkeypatch.setattr(rag_service, "embed_text", fake_embed_none)
    monkeypatch.setattr(rag_service, "rerank_documents", fake_rerank)

    async with AsyncSessionLocal() as session:
        doc = await rag_service.create_document_record(
            db=session,
            owner_id="demo_user",
            filename="TEST_RERANK_Policy.md",
            file_type="md",
        )
        md_bytes = (
            "General warranty info for LED lighting products.\n"
            "---page---\n"
            "Detailed LED lighting warranty replacement policy: 3 years free driver replacement."
        ).encode("utf-8")
        await rag_service.process_document_ingestion(doc.id, md_bytes, "md")

        hits = await rag_service.hybrid_search(
            db=session,
            owner_id="demo_user",
            query="LED lighting warranty",
            top_k=2,
        )
        assert len(hits) == 2
        assert hits[0].rerank_score == 0.9821
        assert hits[1].rerank_score == 0.4120


@pytest.mark.asyncio
async def test_offline_eval_runner_passes_all_benchmarks() -> None:
    dataset = load_dataset()
    assert len(dataset["pricing_cases"]) >= 6
    assert len(dataset["product_retrieval_cases"]) >= 6
    assert len(dataset["rag_retrieval_cases"]) >= 6

    summary = await run_evaluation(write_report=False)
    assert summary.pricing_passed == summary.pricing_total
    assert summary.product_recall_at_3 >= 0.8
    assert summary.rag_recall_at_3 >= 0.8
