from datetime import datetime
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.quote import QuoteRead

InquiryStatus = Literal["pending", "quoted", "following", "won", "lost"]
ReplyTone = Literal["formal", "friendly", "negotiate"]


class InquiryAnalyzeRequest(BaseModel):
    raw_email: str = Field(..., min_length=5, description="Raw foreign-language inquiry email")
    tone: ReplyTone = Field(default="formal")
    inquiry_id: uuid.UUID | None = Field(
        default=None,
        description="Optional existing inquiry ID to re-analyze or regenerate",
    )


class InquiryUpdateRequest(BaseModel):
    customer_name: str | None = Field(default=None, max_length=128)
    customer_email: str | None = Field(default=None, max_length=255)
    status: InquiryStatus | None = None
    reply_draft: str | None = None


class InquiryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: str
    customer_name: str
    customer_email: str | None
    raw_email: str
    detected_lang: str | None
    translated_zh: str | None
    parsed_intent: dict[str, Any] | None
    status: str
    reply_draft: str | None
    citations: list[dict[str, Any]]
    token_usage: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime
    latest_quote: QuoteRead | None = None


class InquiryListResponse(BaseModel):
    items: list[InquiryRead]
    total: int
