from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

IncotermType = Literal["EXW", "FOB", "CIF"]


class QuoteItemPatch(BaseModel):
    sku: str = Field(..., min_length=1)
    qty: int = Field(..., ge=1)
    unit_price: Decimal | None = Field(default=None, gt=0)


class QuoteUpdateRequest(BaseModel):
    incoterm: IncotermType | None = None
    destination_port: str | None = Field(default=None, max_length=128)
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    exchange_rate: Decimal | None = Field(default=None, gt=0)
    extra_fee: Decimal | None = Field(default=None, ge=0)
    items: list[QuoteItemPatch] | None = Field(default=None, min_length=1)


class QuoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    inquiry_id: uuid.UUID
    quote_no: str
    incoterm: str
    destination_port: str | None
    currency: str
    exchange_rate: Decimal
    items: list[dict[str, Any]]
    extra_fee: Decimal
    total_amount: Decimal
    total_cbm: Decimal
    total_weight_kg: Decimal
    created_at: datetime
    updated_at: datetime
