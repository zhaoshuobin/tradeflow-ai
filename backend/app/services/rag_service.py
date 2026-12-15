from dataclasses import dataclass
import io
import logging
import re
import uuid

from pypdf import PdfReader
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.services.embedding_service import embed_texts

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
