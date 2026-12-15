from decimal import Decimal
import uuid

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import CurrentUser, DbSession
from app.models.inquiry import Inquiry
from app.models.product import Product
from app.models.quote import Quote
from app.schemas.quote import QuoteRead, QuoteUpdateRequest
from app.services import pdf_service, pricing_engine
from app.services.pricing_engine import QuoteLineInput, QuoteProductSpec

router = APIRouter(prefix="/quotes", tags=["quotes"])


async def _get_owned_quote(
    db: DbSession,
    quote_id: uuid.UUID,
    owner_id: str,
) -> Quote:
    quote = await db.scalar(
        select(Quote)
        .join(Inquiry, Quote.inquiry_id == Inquiry.id)
        .options(selectinload(Quote.inquiry))
        .where(Quote.id == quote_id, Inquiry.owner_id == owner_id)
    )
    if quote is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quote {quote_id} not found",
        )
    return quote


@router.get("/{quote_id}", response_model=QuoteRead)
async def get_quote(
    quote_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> QuoteRead:
    quote = await _get_owned_quote(db, quote_id, current_user)
    return QuoteRead.model_validate(quote)


@router.patch("/{quote_id}", response_model=QuoteRead)
async def update_quote(
    quote_id: uuid.UUID,
    payload: QuoteUpdateRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> QuoteRead:
    """Recalculate quote deterministically via pricing_engine after salesperson edits."""
    quote = await _get_owned_quote(db, quote_id, current_user)

    incoterm = payload.incoterm or quote.incoterm
    destination_port = (
        payload.destination_port
        if payload.destination_port is not None
        else quote.destination_port
    )
    currency = payload.currency or quote.currency
    exchange_rate = (
        payload.exchange_rate
        if payload.exchange_rate is not None
        else Decimal(str(quote.exchange_rate))
    )
    extra_fee = (
        payload.extra_fee
        if payload.extra_fee is not None
        else Decimal(str(quote.extra_fee))
    )

    if payload.items is not None:
        line_inputs = [
            QuoteLineInput(
                sku=item.sku,
                qty=item.qty,
                unit_price_override=item.unit_price,
            )
            for item in payload.items
        ]
    else:
        line_inputs = [
            QuoteLineInput(
                sku=str(item["sku"]),
                qty=int(item["qty"]),
                unit_price_override=Decimal(str(item["unit_price"])),
            )
            for item in (quote.items or [])
        ]

    requested_skus = [line.sku for line in line_inputs]
    products = list(
        (
            await db.scalars(
                select(Product).where(
                    Product.owner_id == current_user,
                    Product.sku.in_(requested_skus),
                )
            )
        ).all()
    )
    catalog = {p.sku: QuoteProductSpec.from_orm_product(p) for p in products}
    missing = [sku for sku in requested_skus if sku not in catalog]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown SKU(s) in quote items: {', '.join(missing)}",
        )

    try:
        calc = pricing_engine.calculate_quote(
            lines=line_inputs,
            product_catalog=catalog,
            incoterm=incoterm,
            currency=currency,
            exchange_rate=exchange_rate,
            extra_fee=extra_fee,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    quote.incoterm = calc.incoterm
    quote.destination_port = destination_port
    quote.currency = calc.currency
    quote.exchange_rate = calc.exchange_rate
    quote.items = [item.to_quote_item_dict() for item in calc.items]
    quote.extra_fee = calc.extra_fee
    quote.total_amount = calc.total_amount
    quote.total_cbm = calc.total_cbm
    quote.total_weight_kg = calc.total_weight_kg

    await db.commit()
    await db.refresh(quote)
    return QuoteRead.model_validate(quote)


@router.get("/{quote_id}/pdf")
async def export_quote_pdf(
    quote_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> Response:
    quote = await _get_owned_quote(db, quote_id, current_user)
    pdf_bytes = pdf_service.generate_quotation_pdf(quote)
    filename = f"{quote.quote_no}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
