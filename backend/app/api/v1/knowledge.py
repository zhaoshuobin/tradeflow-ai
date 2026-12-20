import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select

from app.core.demo_guard import ensure_demo_doc_deletable
from app.core.deps import CurrentUser, DbSession
from app.models.knowledge import KnowledgeDocument
from app.schemas.knowledge import (
    KnowledgeDocumentListResponse,
    KnowledgeDocumentRead,
    KnowledgeSearchHit,
    KnowledgeSearchResponse,
)
from app.services import rag_service
from app.services.rag_service import KnowledgeNotFoundError

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge_base(
    current_user: CurrentUser,
    db: DbSession,
    q: str = Query(..., min_length=1, description="Search query"),
    top_k: int = Query(default=5, ge=1, le=20),
) -> KnowledgeSearchResponse:
    hits = await rag_service.hybrid_search(
        db=db,
        owner_id=current_user,
        query=q,
        top_k=top_k,
    )
    return KnowledgeSearchResponse(
        query=q,
        hits=[
            KnowledgeSearchHit(
                chunk_id=h.chunk_id,
                document_id=h.document_id,
                doc_name=h.doc_name,
                page_number=h.page_number,
                content=h.content,
                snippet=h.snippet,
                rrf_score=h.rrf_score,
                rerank_score=h.rerank_score,
                vector_rank=h.vector_rank,
                keyword_rank=h.keyword_rank,
            )
            for h in hits
        ],
    )


@router.get("/documents", response_model=KnowledgeDocumentListResponse)
async def list_knowledge_documents(
    current_user: CurrentUser,
    db: DbSession,
) -> KnowledgeDocumentListResponse:
    items, total = await rag_service.list_documents(db=db, owner_id=current_user)
    return KnowledgeDocumentListResponse(
        items=[KnowledgeDocumentRead.model_validate(item) for item in items],
        total=total,
    )


@router.post(
    "/upload",
    response_model=KnowledgeDocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_knowledge_document(
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
) -> KnowledgeDocumentRead:
    filename = (file.filename or "").strip()
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    try:
        file_type = rag_service.detect_file_type(filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    doc = await rag_service.create_document_record(
        db=db,
        owner_id=current_user,
        filename=filename,
        file_type=file_type,
    )
    background_tasks.add_task(
        rag_service.process_document_ingestion,
        doc.id,
        file_bytes,
        file_type,
    )
    return KnowledgeDocumentRead.model_validate(doc)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_document(
    document_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> Response:
    doc = await db.scalar(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.owner_id == current_user,
        )
    )
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge document '{document_id}' not found",
        )
    ensure_demo_doc_deletable(current_user, doc.filename)
    try:
        await rag_service.delete_document(
            db=db,
            owner_id=current_user,
            document_id=document_id,
        )
    except KnowledgeNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
