from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class KnowledgeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: str
    filename: str
    file_type: str
    status: str
    chunk_count: int
    error_msg: str | None
    created_at: datetime


class KnowledgeDocumentListResponse(BaseModel):
    items: list[KnowledgeDocumentRead]
    total: int


class KnowledgeSearchHit(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    doc_name: str
    page_number: int
    content: str
    snippet: str
    rrf_score: float
    rerank_score: float | None = None
    vector_rank: int | None = None
    keyword_rank: int | None = None


class KnowledgeSearchResponse(BaseModel):
    query: str
    hits: list[KnowledgeSearchHit]
