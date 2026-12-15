from decimal import Decimal

from scripts.seed_data import SEED_INQUIRIES, SEED_PRODUCTS


def test_seed_products_count_and_unique_skus() -> None:
    assert len(SEED_PRODUCTS) == 10
    skus = [item["sku"] for item in SEED_PRODUCTS]
    assert len(set(skus)) == 10


def test_seed_products_moq_tiers_and_packaging_valid() -> None:
    for product in SEED_PRODUCTS:
        assert product["pcs_per_carton"] > 0
        assert isinstance(product["carton_cbm"], Decimal) and product["carton_cbm"] > 0
        assert isinstance(product["carton_weight_kg"], Decimal) and product["carton_weight_kg"] > 0
        assert product["hs_code"]

        tiers = product["moq_tiers"]
        assert len(tiers) >= 2
        qtys = [tier["min_qty"] for tier in tiers]
        prices = [tier["unit_price_usd"] for tier in tiers]
        assert qtys == sorted(qtys)
        assert prices == sorted(prices, reverse=True)


def test_seed_inquiries_multilingual() -> None:
    assert len(SEED_INQUIRIES) == 3
    langs = {item["detected_lang"] for item in SEED_INQUIRIES}
    assert langs == {"English", "Spanish", "German"}
    for inquiry in SEED_INQUIRIES:
        assert inquiry["customer_name"]
        assert inquiry["customer_email"]
        assert len(inquiry["raw_email"]) > 100
