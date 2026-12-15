import csv
from decimal import Decimal, InvalidOperation
import io
import json
import logging
from typing import Any
import uuid

from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.product import Product
from app.schemas.product import (
    MoqTier,
    ProductCreate,
    ProductImportError,
    ProductImportResult,
    ProductUpdate,
)
from app.services.embedding_service import build_product_embedding_text, embed_texts

logger = logging.getLogger(__name__)


class ProductConflictError(Exception):
    pass


class ProductNotFoundError(Exception):
    pass


async def list_products(
    db: AsyncSession,
    owner_id: str,
    q: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Product], int]:
    filters = [Product.owner_id == owner_id]
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                Product.sku.ilike(pattern),
                Product.name_en.ilike(pattern),
                Product.name_zh.ilike(pattern),
                Product.hs_code.ilike(pattern),
            )
        )

    total = await db.scalar(select(func.count(Product.id)).where(*filters))
    stmt = (
        select(Product)
        .where(*filters)
        .order_by(Product.created_at.desc(), Product.sku.asc())
        .offset(skip)
        .limit(limit)
    )
    items = list((await db.scalars(stmt)).all())
    return items, int(total or 0)


async def get_product(
    db: AsyncSession,
    owner_id: str,
    product_id: uuid.UUID,
) -> Product:
    product = await db.scalar(
        select(Product).where(
            Product.id == product_id,
            Product.owner_id == owner_id,
        )
    )
    if product is None:
        raise ProductNotFoundError(f"Product {product_id} not found")
    return product


async def create_product(
    db: AsyncSession,
    owner_id: str,
    payload: ProductCreate,
) -> Product:
    existing = await db.scalar(select(Product).where(Product.sku == payload.sku))
    if existing is not None:
        raise ProductConflictError(f"SKU '{payload.sku}' already exists")

    product = Product(
        owner_id=owner_id,
        sku=payload.sku,
        name_en=payload.name_en,
        name_zh=payload.name_zh,
        specs=payload.specs,
        moq_tiers=[tier.to_json_dict() for tier in payload.moq_tiers],
        pcs_per_carton=payload.pcs_per_carton,
        carton_cbm=payload.carton_cbm,
        carton_weight_kg=payload.carton_weight_kg,
        hs_code=payload.hs_code,
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


async def update_product(
    db: AsyncSession,
    owner_id: str,
    product_id: uuid.UUID,
    payload: ProductUpdate,
) -> Product:
    product = await get_product(db, owner_id, product_id)
    update_data = payload.model_dump(exclude_unset=True)

    new_sku = update_data.get("sku")
    if new_sku and new_sku != product.sku:
        conflict = await db.scalar(
            select(Product).where(Product.sku == new_sku, Product.id != product.id)
        )
        if conflict is not None:
            raise ProductConflictError(f"SKU '{new_sku}' already exists")

    if "moq_tiers" in update_data and payload.moq_tiers is not None:
        update_data["moq_tiers"] = [tier.to_json_dict() for tier in payload.moq_tiers]

    for field, value in update_data.items():
        setattr(product, field, value)

    await db.commit()
    await db.refresh(product)
    return product


async def delete_product(
    db: AsyncSession,
    owner_id: str,
    product_id: uuid.UUID,
) -> None:
    product = await get_product(db, owner_id, product_id)
    await db.delete(product)
    await db.commit()


def _parse_specs_cell(raw: str | None) -> dict[str, Any]:
    if not raw or not raw.strip():
        return {}
    parsed = json.loads(raw.strip())
    if not isinstance(parsed, dict):
        raise ValueError("specs must be a JSON object")
    return parsed


def _parse_moq_tiers_cell(raw: str | None) -> list[MoqTier]:
    if not raw or not raw.strip():
        return []
    text = raw.strip()
    if text.startswith("["):
        parsed = json.loads(text)
        if not isinstance(parsed, list):
            raise ValueError("moq_tiers JSON must be a list")
        return [MoqTier.model_validate(item) for item in parsed]

    # Shorthand format: "100:12.5;500:10.2"
    tiers: list[MoqTier] = []
    for segment in text.split(";"):
        seg = segment.strip()
        if not seg:
            continue
        if ":" not in seg:
            raise ValueError(f"Invalid moq_tiers segment '{seg}', expected 'qty:price'")
        qty_str, price_str = seg.split(":", 1)
        tiers.append(
            MoqTier(
                min_qty=int(qty_str.strip()),
                unit_price_usd=Decimal(price_str.strip()),
            )
        )
    return tiers


async def import_products_from_csv(
    db: AsyncSession,
    owner_id: str,
    csv_bytes: bytes,
) -> tuple[ProductImportResult, list[uuid.UUID]]:
    try:
        decoded = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV file must be UTF-8 encoded") from exc

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row")

    required_headers = {
        "sku",
        "name_en",
        "name_zh",
        "pcs_per_carton",
        "carton_cbm",
        "carton_weight_kg",
    }
    normalized_headers = {h.strip() for h in reader.fieldnames if h}
    missing_headers = required_headers - normalized_headers
    if missing_headers:
        raise ValueError(
            f"Missing required CSV columns: {', '.join(sorted(missing_headers))}"
        )

    created = 0
    updated = 0
    errors: list[ProductImportError] = []
    affected_ids: list[uuid.UUID] = []

    for row_index, raw_row in enumerate(reader, start=2):
        row = {
            (k.strip() if k else ""): (v.strip() if isinstance(v, str) else "")
            for k, v in raw_row.items()
        }
        sku_val = row.get("sku", "")
        try:
            specs = _parse_specs_cell(row.get("specs"))
            moq_tiers = _parse_moq_tiers_cell(row.get("moq_tiers"))
            payload = ProductCreate(
                sku=sku_val,
                name_en=row.get("name_en", ""),
                name_zh=row.get("name_zh", ""),
                specs=specs,
                moq_tiers=moq_tiers,
                pcs_per_carton=int(row.get("pcs_per_carton", "0")),
                carton_cbm=Decimal(row.get("carton_cbm", "0")),
                carton_weight_kg=Decimal(row.get("carton_weight_kg", "0")),
                hs_code=row.get("hs_code") or None,
            )
        except (ValueError, InvalidOperation, json.JSONDecodeError, ValidationError) as exc:
            errors.append(
                ProductImportError(
                    row=row_index,
                    sku=sku_val or None,
                    message=str(exc),
                )
            )
            continue

        existing = await db.scalar(select(Product).where(Product.sku == payload.sku))
        if existing is not None:
            if existing.owner_id != owner_id:
                errors.append(
                    ProductImportError(
                        row=row_index,
                        sku=payload.sku,
                        message="SKU belongs to another owner",
                    )
                )
                continue
            existing.name_en = payload.name_en
            existing.name_zh = payload.name_zh
            existing.specs = payload.specs
            existing.moq_tiers = [t.to_json_dict() for t in payload.moq_tiers]
            existing.pcs_per_carton = payload.pcs_per_carton
            existing.carton_cbm = payload.carton_cbm
            existing.carton_weight_kg = payload.carton_weight_kg
            existing.hs_code = payload.hs_code
            updated += 1
            affected_ids.append(existing.id)
        else:
            new_product = Product(
                owner_id=owner_id,
                sku=payload.sku,
                name_en=payload.name_en,
                name_zh=payload.name_zh,
                specs=payload.specs,
                moq_tiers=[t.to_json_dict() for t in payload.moq_tiers],
                pcs_per_carton=payload.pcs_per_carton,
                carton_cbm=payload.carton_cbm,
                carton_weight_kg=payload.carton_weight_kg,
                hs_code=payload.hs_code,
            )
            db.add(new_product)
            await db.flush()
            created += 1
            affected_ids.append(new_product.id)

    await db.commit()
    return (
        ProductImportResult(
            created=created,
            updated=updated,
            failed=len(errors),
            errors=errors,
        ),
        affected_ids,
    )


async def refresh_product_embeddings(product_ids: list[uuid.UUID]) -> None:
    """Background task to generate and persist embeddings for one or more products."""
    if not product_ids:
        return

    async with AsyncSessionLocal() as session:
        products = list(
            (await session.scalars(select(Product).where(Product.id.in_(product_ids)))).all()
        )
        if not products:
            return

        texts = [
            build_product_embedding_text(
                sku=p.sku,
                name_en=p.name_en,
                name_zh=p.name_zh,
                specs=p.specs,
                hs_code=p.hs_code,
            )
            for p in products
        ]
        vectors = await embed_texts(texts)
        if not vectors or len(vectors) != len(products):
            return

        for product, vector in zip(products, vectors):
            product.embedding = vector

        await session.commit()
        logger.info("Updated embeddings for %d product(s)", len(products))
