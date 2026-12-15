from dataclasses import dataclass
import io
import logging
import re
import uuid

from pypdf import PdfReader
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.services.embedding_service import embed_text, embed_texts
from app.services.rerank_service import rerank_documents

logger = logging.getLogger(__name__)

DEFAULT_CHUNK_SIZE = 500
DEFAULT_CHUNK_OVERLAP = 80
EMBEDDING_BATCH_SIZE = 32
ALLOWED_FILE_TYPES = {"pdf", "md"}


class KnowledgeNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True)
class TextChunk:
    page_number: int
    content: str


def detect_file_type(filename: str) -> str:
    lower = filename.strip().lower()
    if lower.endswith(".pdf"):
        return "pdf"
    if lower.endswith(".md") or lower.endswith(".markdown"):
        return "md"
    raise ValueError("Unsupported file type. Only .pdf and .md/.markdown files are allowed.")


def extract_pages_from_pdf(file_bytes: bytes) -> list[PageText]:
    reader = PdfReader(io.BytesIO(file_bytes))
    pages: list[PageText] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = raw_text.strip()
        if cleaned:
            pages.append(PageText(page_number=idx, text=cleaned))
    return pages


def extract_pages_from_markdown(file_bytes: bytes) -> list[PageText]:
    try:
        decoded = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Markdown file must be UTF-8 encoded") from exc

    # Support explicit page breaks (\f or ---page---) while defaulting to page 1
    raw_pages = re.split(r"(?:\f|^\s*---page---\s*$)", decoded, flags=re.MULTILINE)
    pages: list[PageText] = []
    for idx, section in enumerate(raw_pages, start=1):
        cleaned = section.strip()
        if cleaned:
            pages.append(PageText(page_number=idx, text=cleaned))
    return pages


def sliding_window_chunk(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and < chunk_size")

    normalized = re.sub(r"\r\n?", "\n", text).strip()
    if not normalized:
        return []
    if len(normalized) <= chunk_size:
        return [normalized]

    chunks: list[str] = []
    start = 0
    total_len = len(normalized)

    while start < total_len:
        end = min(start + chunk_size, total_len)

        # Prefer breaking on paragraph / sentence boundary near the end of window
        if end < total_len:
            search_start = max(start + chunk_size // 2, end - 100)
            boundary = -1
            for sep in ("\n\n", "\n", "。", ". ", "! ", "? ", "；", "; "):
                pos = normalized.rfind(sep, search_start, end)
                if pos > boundary:
                    boundary = pos + len(sep)
            if boundary > start:
                end = boundary

        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= total_len:
            break

        next_start = max(end - overlap, start + 1)
        start = next_start

    return chunks


def parse_and_chunk_document(
    file_bytes: bytes,
    file_type: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[TextChunk]:
    if file_type == "pdf":
        pages = extract_pages_from_pdf(file_bytes)
    elif file_type == "md":
        pages = extract_pages_from_markdown(file_bytes)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    result: list[TextChunk] = []
    for page in pages:
        for piece in sliding_window_chunk(page.text, chunk_size=chunk_size, overlap=overlap):
            result.append(TextChunk(page_number=page.page_number, content=piece))
    return result


async def create_document_record(
    db: AsyncSession,
    owner_id: str,
    filename: str,
    file_type: str,
) -> KnowledgeDocument:
    doc = KnowledgeDocument(
        owner_id=owner_id,
        filename=filename,
        file_type=file_type,
        status="pending",
        chunk_count=0,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc


async def list_documents(
    db: AsyncSession,
    owner_id: str,
) -> tuple[list[KnowledgeDocument], int]:
    total = await db.scalar(
        select(func.count(KnowledgeDocument.id)).where(
            KnowledgeDocument.owner_id == owner_id
        )
    )
    stmt = (
        select(KnowledgeDocument)
        .where(KnowledgeDocument.owner_id == owner_id)
        .order_by(KnowledgeDocument.created_at.desc())
    )
    items = list((await db.scalars(stmt)).all())
    return items, int(total or 0)


async def delete_document(
    db: AsyncSession,
    owner_id: str,
    document_id: uuid.UUID,
) -> None:
    doc = await db.scalar(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.owner_id == owner_id,
        )
    )
    if doc is None:
        raise KnowledgeNotFoundError(f"Knowledge document {document_id} not found")
    await db.delete(doc)
    await db.commit()


async def process_document_ingestion(
    document_id: uuid.UUID,
    file_bytes: bytes,
    file_type: str,
) -> None:
    """Background task: parse document by page, chunk with sliding window, embed, and persist."""
    async with AsyncSessionLocal() as session:
        doc = await session.scalar(
            select(KnowledgeDocument).where(KnowledgeDocument.id == document_id)
        )
        if doc is None:
            return

        doc.status = "processing"
        doc.error_msg = None
        await session.commit()

        try:
            chunks = parse_and_chunk_document(
                file_bytes=file_bytes,
                file_type=file_type,
                chunk_size=DEFAULT_CHUNK_SIZE,
                overlap=DEFAULT_CHUNK_OVERLAP,
            )
            if not chunks:
                raise ValueError("No extractable text content found in document")

            all_embeddings: list[list[float] | None] = []
            for offset in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
                batch_texts = [c.content for c in chunks[offset : offset + EMBEDDING_BATCH_SIZE]]
                batch_vectors = await embed_texts(batch_texts)
                if batch_vectors and len(batch_vectors) == len(batch_texts):
                    all_embeddings.extend(batch_vectors)
                else:
                    all_embeddings.extend([None] * len(batch_texts))

            # Replace any stale chunks if re-processed
            await session.execute(
                delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
            )
            for chunk, vector in zip(chunks, all_embeddings):
                session.add(
                    KnowledgeChunk(
                        document_id=document_id,
                        page_number=chunk.page_number,
                        content=chunk.content,
                        embedding=vector,
                    )
                )

            doc.chunk_count = len(chunks)
            doc.status = "ready"
            doc.error_msg = None
            await session.commit()
            logger.info(
                "Ingested knowledge document %s (%s): %d chunks",
                document_id,
                doc.filename,
                len(chunks),
            )
        except Exception as exc:
            await session.rollback()
            doc = await session.scalar(
                select(KnowledgeDocument).where(KnowledgeDocument.id == document_id)
            )
            if doc is not None:
                doc.status = "failed"
                doc.error_msg = str(exc)[:1000]
                await session.commit()
            logger.exception("Failed to ingest knowledge document %s", document_id)


@dataclass(frozen=True)
class HybridSearchHit:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    doc_name: str
    page_number: int
    content: str
    snippet: str
    rrf_score: float
    vector_rank: int | None
    keyword_rank: int | None
    rerank_score: float | None = None


def tokenize_query(query: str) -> list[str]:
    """Extract alphanumeric/SKU tokens and CJK terms for keyword matching."""
    cleaned = query.strip()
    if not cleaned:
        return []

    raw_tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]{1,}|[\u4e00-\u9fff]{2,}", cleaned)
    seen: set[str] = set()
    tokens: list[str] = []
    for tok in raw_tokens:
        key = tok.lower()
        if key not in seen:
            seen.add(key)
            tokens.append(tok)
        if len(tokens) >= 10:
            break

    if not tokens:
        return [cleaned]
    return tokens


def rrf_fuse_ranks(
    vector_ids: list[uuid.UUID],
    keyword_ids: list[uuid.UUID],
    rrf_k: int = 60,
) -> list[tuple[uuid.UUID, float, int | None, int | None]]:
    """Reciprocal Rank Fusion over vector and keyword candidate rankings."""
    vector_rank_map: dict[uuid.UUID, int] = {
        cid: rank for rank, cid in enumerate(vector_ids, start=1)
    }
    keyword_rank_map: dict[uuid.UUID, int] = {
        cid: rank for rank, cid in enumerate(keyword_ids, start=1)
    }

    all_ids = set(vector_rank_map.keys()) | set(keyword_rank_map.keys())
    scored: list[tuple[uuid.UUID, float, int | None, int | None]] = []
    for cid in all_ids:
        v_rank = vector_rank_map.get(cid)
        k_rank = keyword_rank_map.get(cid)
        score = 0.0
        if v_rank is not None:
            score += 1.0 / (rrf_k + v_rank)
        if k_rank is not None:
            score += 1.0 / (rrf_k + k_rank)
        scored.append((cid, round(score, 6), v_rank, k_rank))

    scored.sort(
        key=lambda item: (
            -item[1],
            item[2] if item[2] is not None else 10**9,
            item[3] if item[3] is not None else 10**9,
        )
    )
    return scored


def build_snippet(content: str, tokens: list[str], max_len: int = 240) -> str:
    compact = re.sub(r"\s+", " ", content).strip()
    if len(compact) <= max_len:
        return compact

    lower_compact = compact.lower()
    hit_pos = -1
    for tok in tokens:
        pos = lower_compact.find(tok.lower())
        if pos != -1:
            hit_pos = pos
            break

    if hit_pos == -1 or hit_pos < max_len // 2:
        return compact[: max_len - 1].rstrip() + "…"

    start = max(0, hit_pos - 60)
    end = min(len(compact), start + max_len)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(compact) else ""
    return f"{prefix}{compact[start:end].strip()}{suffix}"


async def hybrid_search(
    db: AsyncSession,
    owner_id: str,
    query: str,
    top_k: int = 5,
    rrf_k: int = 60,
) -> list[HybridSearchHit]:
    """Hybrid retrieval combining pgvector cosine distance and Postgres keyword matching via RRF."""
    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    candidate_limit = max(top_k * 3, 15)
    tokens = tokenize_query(cleaned_query)

    chunk_meta: dict[uuid.UUID, tuple[uuid.UUID, str, int, str]] = {}

    # 1. Vector similarity branch (pgvector cosine distance)
    vector_ids: list[uuid.UUID] = []
    query_vector = await embed_text(cleaned_query)
    if query_vector is not None:
        vec_stmt = (
            select(
                KnowledgeChunk.id,
                KnowledgeChunk.document_id,
                KnowledgeDocument.filename,
                KnowledgeChunk.page_number,
                KnowledgeChunk.content,
            )
            .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(
                KnowledgeDocument.owner_id == owner_id,
                KnowledgeDocument.status == "ready",
                KnowledgeChunk.embedding.is_not(None),
            )
            .order_by(KnowledgeChunk.embedding.cosine_distance(query_vector).asc())
            .limit(candidate_limit)
        )
        vec_rows = (await db.execute(vec_stmt)).all()
        for row in vec_rows:
            cid, doc_id, filename, page_num, content = row
            vector_ids.append(cid)
            chunk_meta[cid] = (doc_id, filename, page_num, content)

    # 2. Keyword matching branch (Postgres ILIKE + token hit scoring)
    keyword_ids: list[uuid.UUID] = []
    if tokens:
        ilike_filters = [KnowledgeChunk.content.ilike(f"%{tok}%") for tok in tokens]
        kw_stmt = (
            select(
                KnowledgeChunk.id,
                KnowledgeChunk.document_id,
                KnowledgeDocument.filename,
                KnowledgeChunk.page_number,
                KnowledgeChunk.content,
            )
            .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(
                KnowledgeDocument.owner_id == owner_id,
                KnowledgeDocument.status == "ready",
                or_(*ilike_filters),
            )
            .limit(candidate_limit * 2)
        )
        kw_rows = (await db.execute(kw_stmt)).all()
        query_lower = cleaned_query.lower()

        scored_kw: list[tuple[int, int, uuid.UUID]] = []
        for row in kw_rows:
            cid, doc_id, filename, page_num, content = row
            chunk_meta[cid] = (doc_id, filename, page_num, content)
            content_lower = content.lower()
            matched_tokens = sum(1 for tok in tokens if tok.lower() in content_lower)
            exact_bonus = 2 if query_lower in content_lower else 0
            scored_kw.append((matched_tokens + exact_bonus, matched_tokens, cid))

        scored_kw.sort(key=lambda item: (-item[0], -item[1]))
        keyword_ids = [item[2] for item in scored_kw[:candidate_limit]]

    # 3. RRF Fusion + Optional Cross-Encoder Rerank
    fused = rrf_fuse_ranks(vector_ids=vector_ids, keyword_ids=keyword_ids, rrf_k=rrf_k)
    rerank_pool_size = max(top_k * 2, 10)
    pool = fused[:rerank_pool_size]

    candidate_hits: list[HybridSearchHit] = []
    for cid, score, v_rank, k_rank in pool:
        doc_id, filename, page_num, content = chunk_meta[cid]
        candidate_hits.append(
            HybridSearchHit(
                chunk_id=cid,
                document_id=doc_id,
                doc_name=filename,
                page_number=page_num,
                content=content,
                snippet=build_snippet(content, tokens),
                rrf_score=score,
                vector_rank=v_rank,
                keyword_rank=k_rank,
            )
        )

    if len(candidate_hits) > 1:
        reranked = await rerank_documents(
            query=cleaned_query,
            documents=[hit.content for hit in candidate_hits],
            top_n=top_k,
        )
        if reranked:
            return [
                HybridSearchHit(
                    chunk_id=candidate_hits[item.index].chunk_id,
                    document_id=candidate_hits[item.index].document_id,
                    doc_name=candidate_hits[item.index].doc_name,
                    page_number=candidate_hits[item.index].page_number,
                    content=candidate_hits[item.index].content,
                    snippet=candidate_hits[item.index].snippet,
                    rrf_score=candidate_hits[item.index].rrf_score,
                    vector_rank=candidate_hits[item.index].vector_rank,
                    keyword_rank=candidate_hits[item.index].keyword_rank,
                    rerank_score=item.relevance_score,
                )
                for item in reranked[:top_k]
            ]

    return candidate_hits[:top_k]
