from decimal import Decimal

import pytest

from app.services.pricing_engine import (
    PricingTier,
    QuoteLineInput,
    QuoteProductSpec,
    calculate_quote,
    resolve_tier_unit_price,
)


def _sample_catalog() -> dict[str, QuoteProductSpec]:
    return {
        "LED-WP-50W": QuoteProductSpec(
            sku="LED-WP-50W",
            name_en="50W IP66 Waterproof Outdoor LED Floodlight",
            moq_tiers=[
                PricingTier(min_qty=100, unit_price_usd=Decimal("12.50")),
                PricingTier(min_qty=500, unit_price_usd=Decimal("10.20")),
                PricingTier(min_qty=1000, unit_price_usd=Decimal("9.10")),
            ],
            pcs_per_carton=20,
            carton_cbm=Decimal("0.0480"),
            carton_weight_kg=Decimal("18.50"),
        ),
        "LED-HB-150W": QuoteProductSpec(
            sku="LED-HB-150W",
            name_en="150W UFO Industrial LED High Bay Light",
            moq_tiers=[
                PricingTier(min_qty=50, unit_price_usd=Decimal("36.00")),
                PricingTier(min_qty=200, unit_price_usd=Decimal("31.50")),
                PricingTier(min_qty=500, unit_price_usd=Decimal("28.40")),
            ],
            pcs_per_carton=4,
            carton_cbm=Decimal("0.0620"),
            carton_weight_kg=Decimal("13.20"),
        ),
    }


@pytest.mark.parametrize(
    ("qty", "expected_price", "expected_tier", "expected_below_moq"),
    [
        (1, Decimal("12.50"), 100, True),
        (99, Decimal("12.50"), 100, True),
        (100, Decimal("12.50"), 100, False),
        (499, Decimal("12.50"), 100, False),
        (500, Decimal("10.20"), 500, False),
        (999, Decimal("10.20"), 500, False),
        (1000, Decimal("9.10"), 1000, False),
        (2500, Decimal("9.10"), 1000, False),
    ],
)
def test_resolve_tier_unit_price_boundaries(
    qty: int,
    expected_price: Decimal,
    expected_tier: int,
    expected_below_moq: bool,
) -> None:
    tiers = _sample_catalog()["LED-WP-50W"].moq_tiers
    price, matched_tier, below_moq = resolve_tier_unit_price(tiers, qty)
    assert price == expected_price
    assert matched_tier == expected_tier
    assert below_moq is expected_below_moq


def test_below_moq_adds_warning_and_uses_base_tier() -> None:
    catalog = _sample_catalog()
    result = calculate_quote(
        lines=[QuoteLineInput(sku="LED-WP-50W", qty=30)],
        product_catalog=catalog,
        incoterm="EXW",
    )
    assert result.items[0].below_moq is True
    assert result.items[0].unit_price == Decimal("12.50")
    assert result.items[0].subtotal == Decimal("375.00")
    # 30 / 20 -> ceil = 2 cartons
    assert result.items[0].cartons == 2
    assert result.total_cbm == Decimal("0.0960")
    assert result.total_weight_kg == Decimal("37.00")
    assert result.extra_fee == Decimal("0.00")
    assert result.total_amount == Decimal("375.00")
    assert len(result.warnings) == 1
    assert "below MOQ" in result.warnings[0]


def test_carton_ceil_rounding_boundary() -> None:
    catalog = _sample_catalog()
    exact = calculate_quote(
        lines=[QuoteLineInput(sku="LED-WP-50W", qty=500)],
        product_catalog=catalog,
        incoterm="EXW",
    )
    plus_one = calculate_quote(
        lines=[QuoteLineInput(sku="LED-WP-50W", qty=501)],
        product_catalog=catalog,
        incoterm="EXW",
    )
    assert exact.total_cartons == 25
    assert plus_one.total_cartons == 26
    assert plus_one.total_cbm == Decimal("1.2480")
    assert plus_one.total_weight_kg == Decimal("481.00")


def test_multi_sku_aggregation_and_fob_default_fee() -> None:
    catalog = _sample_catalog()
    result = calculate_quote(
        lines=[
            QuoteLineInput(sku="LED-WP-50W", qty=500),   # 500 * 10.20 = 5100.00, 25 ctns
            QuoteLineInput(sku="LED-HB-150W", qty=200),  # 200 * 31.50 = 6300.00, 50 ctns
        ],
        product_catalog=catalog,
        incoterm="FOB",
    )
    assert result.warnings == []
    assert result.items_subtotal == Decimal("11400.00")
    assert result.extra_fee == Decimal("350.00")
    assert result.total_amount == Decimal("11750.00")
    assert result.total_cartons == 75
    # 25 * 0.0480 (1.2000) + 50 * 0.0620 (3.1000) = 4.3000
    assert result.total_cbm == Decimal("4.3000")
    # 25 * 18.50 (462.50) + 50 * 13.20 (660.00) = 1122.50
    assert result.total_weight_kg == Decimal("1122.50")


def test_cif_fee_and_currency_exchange_rate_conversion() -> None:
    catalog = _sample_catalog()
    result = calculate_quote(
        lines=[QuoteLineInput(sku="LED-WP-50W", qty=500)],
        product_catalog=catalog,
        incoterm="CIF",
        currency="EUR",
        exchange_rate=Decimal("0.9200"),
    )
    # Unit price: 10.20 * 0.92 = 9.384 -> 9.38
    assert result.items[0].unit_price == Decimal("9.38")
    assert result.items_subtotal == Decimal("4690.00")
    # Freight & local: (350 + 120 * 1.2000) * 0.92 = 494 * 0.92 = 454.48
    # Insurance: 4690.00 * 0.003 = 14.07 -> total extra_fee = 468.55
    assert result.extra_fee == Decimal("468.55")
    assert result.total_amount == Decimal("5158.55")


def test_manual_unit_price_and_extra_fee_overrides() -> None:
    catalog = _sample_catalog()
    result = calculate_quote(
        lines=[
            QuoteLineInput(
                sku="LED-WP-50W",
                qty=500,
                unit_price_override=Decimal("9.85"),
            )
        ],
        product_catalog=catalog,
        incoterm="FOB",
        extra_fee=Decimal("280.00"),
    )
    assert result.items[0].unit_price == Decimal("9.85")
    assert result.items_subtotal == Decimal("4925.00")
    assert result.extra_fee == Decimal("280.00")
    assert result.total_amount == Decimal("5205.00")


def test_invalid_inputs_raise_clear_errors() -> None:
    catalog = _sample_catalog()
    with pytest.raises(ValueError, match="At least one"):
        calculate_quote(lines=[], product_catalog=catalog)

    with pytest.raises(ValueError, match="Unsupported incoterm"):
        calculate_quote(
            lines=[QuoteLineInput(sku="LED-WP-50W", qty=100)],
            product_catalog=catalog,
            incoterm="DDP",
        )

    with pytest.raises(KeyError, match="UNKNOWN-SKU"):
        calculate_quote(
            lines=[QuoteLineInput(sku="UNKNOWN-SKU", qty=100)],
            product_catalog=catalog,
        )

    with pytest.raises(ValueError, match="extra_fee"):
        calculate_quote(
            lines=[QuoteLineInput(sku="LED-WP-50W", qty=100)],
            product_catalog=catalog,
            extra_fee=Decimal("-10.00"),
        )
