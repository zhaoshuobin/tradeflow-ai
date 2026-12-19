from decimal import Decimal

from app.services.rag_service import parse_and_chunk_document
from scripts.seed_data import (
    SEED_DOCS_DIR,
    SEED_INQUIRIES,
    SEED_KNOWLEDGE_FILES,
    SEED_PRODUCTS,
)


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


def test_seed_knowledge_docs_exist_and_parse_multipage() -> None:
    assert len(SEED_KNOWLEDGE_FILES) == 3
    for filename in SEED_KNOWLEDGE_FILES:
        doc_path = SEED_DOCS_DIR / filename
        assert doc_path.exists(), f"Missing seed doc: {doc_path}"
        chunks = parse_and_chunk_document(doc_path.read_bytes(), file_type="md")
        assert len(chunks) >= 3
        pages = {chunk.page_number for chunk in chunks}
        assert {1, 2, 3}.issubset(pages)
