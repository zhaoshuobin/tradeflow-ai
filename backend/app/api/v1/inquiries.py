from urllib.parse import urlparse
import uuid

from fastapi import APIRouter, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.demo_guard import enforce_demo_analyze_rate_limit
from app.core.deps import CurrentUser, DbSession
from app.models.inquiry import Inquiry
from app.schemas.inquiry import (
    InquiryAnalyzeRequest,
    InquiryListResponse,
    InquiryRead,
    InquiryUpdateRequest,
)
from app.schemas.quote import QuoteRead
from app.services.agent_engine import ALLOWED_LLM_HOSTS, analyze_inquiry_stream

router = APIRouter(prefix="/inquiries", tags=["inquiries"])


def _to_inquiry_read(inquiry: Inquiry) -> InquiryRead:
    quotes_sorted = sorted(
        inquiry.quotes,
        key=lambda q: q.created_at,
        reverse=True,
    )
    latest_quote = QuoteRead.model_validate(quotes_sorted[0]) if quotes_sorted else None
    return InquiryRead(
        id=inquiry.id,
        owner_id=inquiry.owner_id,
        customer_name=inquiry.customer_name,
        customer_email=inquiry.customer_email,
        raw_email=inquiry.raw_email,
        detected_lang=inquiry.detected_lang,
        translated_zh=inquiry.translated_zh,
        parsed_intent=inquiry.parsed_intent,
        status=inquiry.status,
        reply_draft=inquiry.reply_draft,
        citations=inquiry.citations or [],
        token_usage=inquiry.token_usage,
        created_at=inquiry.created_at,
        updated_at=inquiry.updated_at,
        latest_quote=latest_quote,
    )


def _validate_llm_base_url(base_url: str | None) -> str | None:
    if not base_url:
        return None
    cleaned = base_url.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or hostname not in ALLOWED_LLM_HOSTS:
        allowed = ", ".join(sorted(ALLOWED_LLM_HOSTS))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported X-LLM-Base-Url. Allowed HTTPS hosts: {allowed}",
        )
    return cleaned


@router.post("/analyze")
async def analyze_inquiry(
    payload: InquiryAnalyzeRequest,
    current_user: CurrentUser,
    db: DbSession,
    x_llm_api_key: str | None = Header(default=None, alias="X-LLM-API-Key"),
    x_llm_base_url: str | None = Header(default=None, alias="X-LLM-Base-Url"),
    x_llm_model: str | None = Header(default=None, alias="X-LLM-Model"),
) -> StreamingResponse:
    # Ephemeral BYOK headers: validated in memory, never logged or persisted.
    validated_base_url = _validate_llm_base_url(x_llm_base_url)
    validated_model = x_llm_model.strip()[:64] if x_llm_model and x_llm_model.strip() else None
    enforce_demo_analyze_rate_limit(
        current_user,
        has_byok=bool(x_llm_api_key and x_llm_api_key.strip()),
        server_limit=settings.demo_analyze_rate_limit_per_hour,
        byok_limit=settings.demo_byok_rate_limit_per_hour,
    )
    generator = analyze_inquiry_stream(
        db=db,
        owner_id=current_user,
        raw_email=payload.raw_email,
        tone=payload.tone,
        inquiry_id=payload.inquiry_id,
        llm_api_key_override=x_llm_api_key,
        llm_base_url_override=validated_base_url,
        llm_model_override=validated_model,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("", response_model=InquiryListResponse)
async def list_inquiries(
    current_user: CurrentUser,
    db: DbSession,
    status_filter: str | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> InquiryListResponse:
    filters = [Inquiry.owner_id == current_user]
    if status_filter:
        filters.append(Inquiry.status == status_filter)

    total = await db.scalar(select(func.count(Inquiry.id)).where(*filters))
    stmt = (
        select(Inquiry)
        .options(selectinload(Inquiry.quotes))
        .where(*filters)
        .order_by(Inquiry.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    inquiries = list((await db.scalars(stmt)).all())
    return InquiryListResponse(
        items=[_to_inquiry_read(item) for item in inquiries],
        total=int(total or 0),
    )


@router.get("/{inquiry_id}", response_model=InquiryRead)
async def get_inquiry(
    inquiry_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> InquiryRead:
    inquiry = await db.scalar(
        select(Inquiry)
        .options(selectinload(Inquiry.quotes))
        .where(Inquiry.id == inquiry_id, Inquiry.owner_id == current_user)
    )
    if inquiry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inquiry {inquiry_id} not found",
        )
    return _to_inquiry_read(inquiry)


@router.patch("/{inquiry_id}", response_model=InquiryRead)
async def update_inquiry(
    inquiry_id: uuid.UUID,
    payload: InquiryUpdateRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> InquiryRead:
    inquiry = await db.scalar(
        select(Inquiry)
        .options(selectinload(Inquiry.quotes))
        .where(Inquiry.id == inquiry_id, Inquiry.owner_id == current_user)
    )
    if inquiry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inquiry {inquiry_id} not found",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(inquiry, field, value)

    await db.commit()
    await db.refresh(inquiry)
    return _to_inquiry_read(inquiry)
