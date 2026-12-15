import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Response, UploadFile, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.knowledge import KnowledgeDocumentListResponse, KnowledgeDocumentRead
from app.services import rag_service
from app.services.rag_service import KnowledgeNotFoundError

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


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
    try:
        await rag_service.delete_document(
            db=db,
            owner_id=current_user,
            document_id=document_id,
        )
    except KnowledgeNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
