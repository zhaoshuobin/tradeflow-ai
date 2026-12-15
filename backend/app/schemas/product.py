from datetime import datetime
from decimal import Decimal
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MoqTier(BaseModel):
    min_qty: int = Field(..., ge=1, description="Minimum order quantity for this tier")
    unit_price_usd: Decimal = Field(..., gt=0, description="Unit price in USD")

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "min_qty": self.min_qty,
            "unit_price_usd": float(self.unit_price_usd),
        }


class ProductBase(BaseModel):
    sku: str = Field(..., min_length=1, max_length=64)
    name_en: str = Field(..., min_length=1, max_length=255)
    name_zh: str = Field(..., min_length=1, max_length=255)
    specs: dict[str, Any] = Field(default_factory=dict)
    moq_tiers: list[MoqTier] = Field(default_factory=list)
    pcs_per_carton: int = Field(..., ge=1)
    carton_cbm: Decimal = Field(..., gt=0)
    carton_weight_kg: Decimal = Field(..., gt=0)
    hs_code: str | None = Field(default=None, max_length=32)

    @field_validator("sku", "name_en", "name_zh")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("hs_code")
    @classmethod
    def normalize_hs_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("moq_tiers")
    @classmethod
    def sort_and_validate_moq_tiers(cls, tiers: list[MoqTier]) -> list[MoqTier]:
        seen_qtys: set[int] = set()
        for tier in tiers:
            if tier.min_qty in seen_qtys:
                raise ValueError(f"Duplicate min_qty in moq_tiers: {tier.min_qty}")
            seen_qtys.add(tier.min_qty)
        return sorted(tiers, key=lambda t: t.min_qty)


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name_en: str | None = Field(default=None, min_length=1, max_length=255)
    name_zh: str | None = Field(default=None, min_length=1, max_length=255)
    specs: dict[str, Any] | None = None
    moq_tiers: list[MoqTier] | None = None
    pcs_per_carton: int | None = Field(default=None, ge=1)
    carton_cbm: Decimal | None = Field(default=None, gt=0)
    carton_weight_kg: Decimal | None = Field(default=None, gt=0)
    hs_code: str | None = Field(default=None, max_length=32)

    @field_validator("sku", "name_en", "name_zh")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("moq_tiers")
    @classmethod
    def sort_optional_moq_tiers(cls, tiers: list[MoqTier] | None) -> list[MoqTier] | None:
        if tiers is None:
            return None
        seen_qtys: set[int] = set()
        for tier in tiers:
            if tier.min_qty in seen_qtys:
                raise ValueError(f"Duplicate min_qty in moq_tiers: {tier.min_qty}")
            seen_qtys.add(tier.min_qty)
        return sorted(tiers, key=lambda t: t.min_qty)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: str
    sku: str
    name_en: str
    name_zh: str
    specs: dict[str, Any]
    moq_tiers: list[MoqTier]
    pcs_per_carton: int
    carton_cbm: Decimal
    carton_weight_kg: Decimal
    hs_code: str | None
    has_embedding: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_orm_model(cls, obj: Any) -> "ProductRead":
        return cls(
            id=obj.id,
            owner_id=obj.owner_id,
            sku=obj.sku,
            name_en=obj.name_en,
            name_zh=obj.name_zh,
            specs=obj.specs or {},
            moq_tiers=obj.moq_tiers or [],
            pcs_per_carton=obj.pcs_per_carton,
            carton_cbm=obj.carton_cbm,
            carton_weight_kg=obj.carton_weight_kg,
            hs_code=obj.hs_code,
            has_embedding=obj.embedding is not None,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )


class ProductListResponse(BaseModel):
    items: list[ProductRead]
    total: int


class ProductImportError(BaseModel):
    row: int
    sku: str | None = None
    message: str


class ProductImportResult(BaseModel):
    created: int
    updated: int
    failed: int
    errors: list[ProductImportError] = Field(default_factory=list)
