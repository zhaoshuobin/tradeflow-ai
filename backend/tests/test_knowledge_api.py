from collections.abc import AsyncGenerator

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete, func, select

from app.core.database import AsyncSessionLocal, engine
from app.core.security import create_access_token
from app.main import app
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.services import rag_service

AUTH_HEADERS = {"Authorization": f"Bearer {create_access_token('demo_user')}"}
HYBRID_TEST_OWNER = "test_rag_hybrid_user"
HYBRID_AUTH_HEADERS = {"Authorization": f"Bearer {create_access_token(HYBRID_TEST_OWNER)}"}


def _build_minimal_pdf(pages_text: list[str]) -> bytes:
    """Build a minimal valid multi-page PDF with Helvetica text streams for testing."""
    objects: list[bytes] = []

    # Obj 1: Catalog, Obj 2: Pages, Obj 3: Font
    page_obj_ids = [4 + i * 2 for i in range(len(pages_text))]
    kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [{kids_ref}] /Count {len(pages_text)} >>\nendobj\n".encode()
    )
    objects.append(
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )

    for idx, text in enumerate(pages_text):
        page_id = 4 + idx * 2
        content_id = page_id + 1
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")

        objects.append(
            (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\n"
                f"endobj\n"
            ).encode()
        )
        objects.append(
            (
                f"{content_id} 0 obj\n"
                f"<< /Length {len(stream)} >>\nstream\n"
            ).encode()
            + stream
            + b"\nendstream\nendobj\n"
        )

    header = b"%PDF-1.4\n"
    offsets: list[int] = []
    body = bytearray()
    current_offset = len(header)
    for obj in objects:
        offsets.append(current_offset)
        body.extend(obj)
        current_offset += len(obj)

    xref_offset = current_offset
    xref = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode())
    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode()
    return header + bytes(body) + b"".join(xref) + trailer


@pytest.fixture(autouse=True)
async def cleanup_test_documents() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(KnowledgeDocument).where(
                (KnowledgeDocument.filename.like("TEST_%"))
                | (KnowledgeDocument.owner_id == HYBRID_TEST_OWNER)
            )
        )
        await session.commit()
    await engine.dispose()


def test_sliding_window_chunk_overlap_and_size() -> None:
    paragraph = "Outdoor LED Floodlight 50W IP66 waterproof CE RoHS certified. " * 25
    chunks = rag_service.sliding_window_chunk(paragraph, chunk_size=500, overlap=80)
    assert len(chunks) >= 3
    assert all(len(c) <= 500 for c in chunks)
    # Consecutive chunks should share overlapping content
    assert chunks[0][-40:] in chunks[1]


@pytest.mark.asyncio
async def test_upload_markdown_list_and_cascade_delete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        return [[0.03] * 1024 for _ in texts]

    monkeypatch.setattr(rag_service, "embed_texts", fake_embed_texts)

    md_text = (
        "# Outdoor LED Export FAQ\n\n"
        + ("Lead time for 500pcs LED-WP-50W is 15 days. CE and RoHS certificates included. " * 15)
        + "\n---page---\n"
        + "# Warranty & Shipping\n\nAll outdoor LED floodlights include a 3-year warranty."
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        upload_resp = await client.post(
            "/api/v1/knowledge/upload",
            files={"file": ("TEST_Export_FAQ.md", md_text.encode("utf-8"), "text/markdown")},
        )
        assert upload_resp.status_code == 201
        doc_id = upload_resp.json()["id"]

        list_resp = await client.get("/api/v1/knowledge/documents")
        assert list_resp.status_code == 200
        docs = list_resp.json()["items"]
        matched = [d for d in docs if d["id"] == doc_id]
        assert len(matched) == 1
        assert matched[0]["status"] == "ready"
        assert matched[0]["chunk_count"] >= 3

        # Verify chunks & embeddings persisted with page numbers
        async with AsyncSessionLocal() as session:
            chunks = list(
                (
                    await session.scalars(
                        select(KnowledgeChunk).where(KnowledgeChunk.document_id == doc_id)
                    )
                ).all()
            )
            assert len(chunks) == matched[0]["chunk_count"]
            assert {c.page_number for c in chunks} == {1, 2}
            assert all(c.embedding is not None for c in chunks)

        # Cascade delete should remove document and all chunks
        del_resp = await client.delete(f"/api/v1/knowledge/{doc_id}")
        assert del_resp.status_code == 204

        async with AsyncSessionLocal() as session:
            remaining = await session.scalar(
                select(func.count(KnowledgeChunk.id)).where(
                    KnowledgeChunk.document_id == doc_id
                )
            )
            assert remaining == 0


@pytest.mark.asyncio
async def test_upload_pdf_and_reject_unsupported_extension(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        return [[0.04] * 1024 for _ in texts]

    monkeypatch.setattr(rag_service, "embed_texts", fake_embed_texts)

    pdf_bytes = _build_minimal_pdf(
        [
            "Page 1: LED-WP-50W IP66 Floodlight CE RoHS certified.",
            "Page 2: PPS-1000W-LFP LiFePO4 battery UN38.3 MSDS ready.",
        ]
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        bad_resp = await client.post(
            "/api/v1/knowledge/upload",
            files={"file": ("TEST_invalid.txt", b"hello", "text/plain")},
        )
        assert bad_resp.status_code == 400

        ok_resp = await client.post(
            "/api/v1/knowledge/upload",
            files={"file": ("TEST_Catalog_2026.pdf", pdf_bytes, "application/pdf")},
        )
        assert ok_resp.status_code == 201
        doc_id = ok_resp.json()["id"]

        async with AsyncSessionLocal() as session:
            doc = await session.scalar(
                select(KnowledgeDocument).where(KnowledgeDocument.id == doc_id)
            )
            assert doc is not None
            assert doc.status == "ready"
            assert doc.chunk_count == 2

            chunks = list(
                (
                    await session.scalars(
                        select(KnowledgeChunk)
                        .where(KnowledgeChunk.document_id == doc_id)
                        .order_by(KnowledgeChunk.page_number.asc())
                    )
                ).all()
            )
            assert [c.page_number for c in chunks] == [1, 2]
            assert "LED-WP-50W" in chunks[0].content
            assert "UN38.3" in chunks[1].content


def test_rrf_fuse_ranks_boosts_dual_match() -> None:
    import uuid

    id_a, id_b, id_c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    # id_b appears in BOTH vector (#2) and keyword (#1) -> should outrank id_a (vector #1 only)
    fused = rag_service.rrf_fuse_ranks(
        vector_ids=[id_a, id_b],
        keyword_ids=[id_b, id_c],
        rrf_k=60,
    )
    assert fused[0][0] == id_b
    assert fused[0][2] == 2  # vector_rank
    assert fused[0][3] == 1  # keyword_rank


@pytest.mark.asyncio
async def test_hybrid_search_endpoint_with_vector_and_keyword_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Chunk 1 gets vector closer to [1, 0, ...], Chunk 2 gets vector closer to [0, 1, ...]
    vec_led = [1.0] + [0.0] * 1023
    vec_battery = [0.0, 1.0] + [0.0] * 1022

    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for t in texts:
            if "UN38.3" in t:
                vectors.append(vec_battery)
            else:
                vectors.append(vec_led)
        return vectors

    async def fake_embed_text(text: str) -> list[float]:
        return vec_battery if "UN38.3" in text else vec_led

    monkeypatch.setattr(rag_service, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(rag_service, "embed_text", fake_embed_text)

    md_text = (
        "LED-WP-50W IP66 floodlight has CE and RoHS certificates, lead time 15 days.\n"
        "---page---\n"
        "PPS-1000W-LFP portable power station carries UN38.3 and MSDS sea freight certificates."
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test", headers=HYBRID_AUTH_HEADERS
    ) as client:
        upload_resp = await client.post(
            "/api/v1/knowledge/upload",
            files={"file": ("TEST_Certs.md", md_text.encode("utf-8"), "text/markdown")},
        )
        assert upload_resp.status_code == 201

        # Dual-branch hybrid search (both vector & keyword match page 2)
        search_resp = await client.get(
            "/api/v1/knowledge/search",
            params={"q": "UN38.3 MSDS battery", "top_k": 3},
        )
        assert search_resp.status_code == 200
        hits = search_resp.json()["hits"]
        assert len(hits) >= 1
        assert hits[0]["doc_name"] == "TEST_Certs.md"
        assert hits[0]["page_number"] == 2
        assert hits[0]["vector_rank"] == 1
        assert hits[0]["keyword_rank"] == 1

        # Keyword-only fallback when embedding API is unavailable
        async def fake_embed_none(_text: str) -> None:
            return None

        monkeypatch.setattr(rag_service, "embed_text", fake_embed_none)
        fallback_resp = await client.get(
            "/api/v1/knowledge/search",
            params={"q": "LED-WP-50W RoHS", "top_k": 3},
        )
        assert fallback_resp.status_code == 200
        fallback_hits = fallback_resp.json()["hits"]
        assert len(fallback_hits) >= 1
        assert fallback_hits[0]["page_number"] == 1
        assert fallback_hits[0]["vector_rank"] is None
        assert fallback_hits[0]["keyword_rank"] == 1
