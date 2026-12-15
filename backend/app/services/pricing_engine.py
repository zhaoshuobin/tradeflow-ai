from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

QUANT_MONEY = Decimal("0.01")
QUANT_CBM = Decimal("0.0001")
QUANT_RATE = Decimal("0.0001")

FOB_LOCAL_FEE_USD = Decimal("350.00")
CIF_FREIGHT_PER_CBM_USD = Decimal("120.00")
CIF_INSURANCE_RATE = Decimal("0.003")

Incoterm = Literal["EXW", "FOB", "CIF"]
VALID_INCOTERMS: set[str] = {"EXW", "FOB", "CIF"}


def round_money(value: Decimal) -> Decimal:
    return value.quantize(QUANT_MONEY, rounding=ROUND_HALF_UP)


def round_cbm(value: Decimal) -> Decimal:
    return value.quantize(QUANT_CBM, rounding=ROUND_HALF_UP)


class PricingTier(BaseModel):
    min_qty: int = Field(..., ge=1)
    unit_price_usd: Decimal = Field(..., gt=0)


class QuoteProductSpec(BaseModel):
    sku: str = Field(..., min_length=1)
    name_en: str = Field(..., min_length=1)
    moq_tiers: list[PricingTier] = Field(..., min_length=1)
    pcs_per_carton: int = Field(..., ge=1)
    carton_cbm: Decimal = Field(..., gt=0)
    carton_weight_kg: Decimal = Field(..., gt=0)

    @classmethod
    def from_orm_product(cls, product: Any) -> "QuoteProductSpec":
        return cls(
            sku=product.sku,
            name_en=product.name_en,
            moq_tiers=[PricingTier.model_validate(t) for t in (product.moq_tiers or [])],
            pcs_per_carton=product.pcs_per_carton,
            carton_cbm=Decimal(str(product.carton_cbm)),
            carton_weight_kg=Decimal(str(product.carton_weight_kg)),
        )


class QuoteLineInput(BaseModel):
    sku: str = Field(..., min_length=1)
    qty: int = Field(..., ge=1)
    unit_price_override: Decimal | None = Field(default=None, gt=0)


class QuoteLineResult(BaseModel):
    sku: str
    name_en: str
    qty: int
    unit_price: Decimal
    subtotal: Decimal
    cartons: int
    cbm: Decimal
    weight_kg: Decimal
    matched_moq_tier: int | None = None
    below_moq: bool = False

    def to_quote_item_dict(self) -> dict[str, Any]:
        """Serialize strictly matching SCHEMA.md quotes.items JSONB contract."""
        return {
            "sku": self.sku,
            "name_en": self.name_en,
            "qty": self.qty,
            "unit_price": float(self.unit_price),
            "subtotal": float(self.subtotal),
            "cartons": self.cartons,
            "cbm": float(self.cbm),
            "weight_kg": float(self.weight_kg),
        }


class QuoteCalculationResult(BaseModel):
    incoterm: Incoterm
    currency: str
    exchange_rate: Decimal
    items: list[QuoteLineResult]
    items_subtotal: Decimal
    extra_fee: Decimal
    total_amount: Decimal
    total_cartons: int
    total_cbm: Decimal
    total_weight_kg: Decimal
    warnings: list[str] = Field(default_factory=list)

    @field_validator("incoterm", mode="before")
    @classmethod
    def normalize_incoterm(cls, value: str) -> str:
        return value.strip().upper()


def resolve_tier_unit_price(
    moq_tiers: list[PricingTier],
    qty: int,
) -> tuple[Decimal, int, bool]:
    """Resolve USD unit price from ascending MOQ tiers.

    Returns (unit_price_usd, matched_min_qty, below_moq).
    If qty is below the minimum MOQ tier, falls back to the lowest tier price
    with below_moq=True so callers can warn the customer transparently.
    """
    if qty < 1:
        raise ValueError("Quantity must be at least 1")
    if not moq_tiers:
        raise ValueError("Product has no MOQ tiers configured")

    sorted_tiers = sorted(moq_tiers, key=lambda t: t.min_qty)
    lowest = sorted_tiers[0]
    if qty < lowest.min_qty:
        return lowest.unit_price_usd, lowest.min_qty, True

    matched = lowest
    for tier in sorted_tiers:
        if qty >= tier.min_qty:
            matched = tier
        else:
            break
    return matched.unit_price_usd, matched.min_qty, False


def estimate_incoterm_extra_fee(
    incoterm: Incoterm,
    items_subtotal: Decimal,
    total_cbm: Decimal,
    exchange_rate: Decimal,
) -> Decimal:
    if incoterm == "EXW":
        return Decimal("0.00")
    if incoterm == "FOB":
        return round_money(FOB_LOCAL_FEE_USD * exchange_rate)
    if incoterm == "CIF":
        freight_and_local = (
            FOB_LOCAL_FEE_USD + CIF_FREIGHT_PER_CBM_USD * total_cbm
        ) * exchange_rate
        insurance = items_subtotal * CIF_INSURANCE_RATE
        return round_money(freight_and_local + insurance)
    raise ValueError(f"Unsupported incoterm: {incoterm}")


def calculate_quote(
    lines: list[QuoteLineInput],
    product_catalog: dict[str, QuoteProductSpec],
    incoterm: str = "FOB",
    currency: str = "USD",
    exchange_rate: Decimal = Decimal("1.0000"),
    extra_fee: Decimal | None = None,
) -> QuoteCalculationResult:
    """Pure Python deterministic quotation calculator.

    Never let an LLM compute prices, cartons, CBM, or totals directly.
    """
    if not lines:
        raise ValueError("At least one quote line item is required")

    normalized_incoterm = incoterm.strip().upper()
    if normalized_incoterm not in VALID_INCOTERMS:
        raise ValueError(
            f"Unsupported incoterm '{incoterm}'. Must be one of: EXW, FOB, CIF."
        )
    typed_incoterm: Incoterm = normalized_incoterm  # type: ignore[assignment]

    normalized_currency = currency.strip().upper()
    if not normalized_currency or len(normalized_currency) > 8:
        raise ValueError(f"Invalid currency code: '{currency}'")

    rate = Decimal(str(exchange_rate)).quantize(QUANT_RATE, rounding=ROUND_HALF_UP)
    if rate <= 0:
        raise ValueError("exchange_rate must be positive")

    if extra_fee is not None and Decimal(str(extra_fee)) < 0:
        raise ValueError("extra_fee cannot be negative")

    computed_lines: list[QuoteLineResult] = []
    warnings: list[str] = []

    for line in lines:
        spec = product_catalog.get(line.sku)
        if spec is None:
            raise KeyError(f"SKU '{line.sku}' not found in product catalog")

        matched_tier_qty: int | None = None
        below_moq = False

        if line.unit_price_override is not None:
            unit_price = round_money(Decimal(str(line.unit_price_override)))
        else:
            usd_unit_price, matched_tier_qty, below_moq = resolve_tier_unit_price(
                spec.moq_tiers,
                line.qty,
            )
            unit_price = round_money(usd_unit_price * rate)
            if below_moq:
                warnings.append(
                    f"SKU {spec.sku} requested {line.qty} pcs is below MOQ "
                    f"({matched_tier_qty} pcs); applied base tier unit price "
                    f"{normalized_currency} {unit_price}."
                )

        subtotal = round_money(unit_price * Decimal(line.qty))
        cartons = math.ceil(line.qty / spec.pcs_per_carton)
        cbm = round_cbm(Decimal(cartons) * spec.carton_cbm)
        weight_kg = round_money(Decimal(cartons) * spec.carton_weight_kg)

        computed_lines.append(
            QuoteLineResult(
                sku=spec.sku,
                name_en=spec.name_en,
                qty=line.qty,
                unit_price=unit_price,
                subtotal=subtotal,
                cartons=cartons,
                cbm=cbm,
                weight_kg=weight_kg,
                matched_moq_tier=matched_tier_qty,
                below_moq=below_moq,
            )
        )

    items_subtotal = round_money(
        sum((item.subtotal for item in computed_lines), Decimal("0.00"))
    )
    total_cartons = sum(item.cartons for item in computed_lines)
    total_cbm = round_cbm(
        sum((item.cbm for item in computed_lines), Decimal("0.0000"))
    )
    total_weight_kg = round_money(
        sum((item.weight_kg for item in computed_lines), Decimal("0.00"))
    )

    if extra_fee is not None:
        final_extra_fee = round_money(Decimal(str(extra_fee)))
    else:
        final_extra_fee = estimate_incoterm_extra_fee(
            incoterm=typed_incoterm,
            items_subtotal=items_subtotal,
            total_cbm=total_cbm,
            exchange_rate=rate,
        )

    total_amount = round_money(items_subtotal + final_extra_fee)

    return QuoteCalculationResult(
        incoterm=typed_incoterm,
        currency=normalized_currency,
        exchange_rate=rate,
        items=computed_lines,
        items_subtotal=items_subtotal,
        extra_fee=final_extra_fee,
        total_amount=total_amount,
        total_cartons=total_cartons,
        total_cbm=total_cbm,
        total_weight_kg=total_weight_kg,
        warnings=warnings,
    )
