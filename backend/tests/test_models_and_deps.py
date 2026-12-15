import pytest

from app import models  # noqa: F401
from app.core.database import Base
from app.core.deps import get_current_user


@pytest.mark.asyncio
async def test_get_current_user_returns_demo_user() -> None:
    user_id = await get_current_user()
    assert user_id == "demo_user"


def test_all_schema_tables_registered() -> None:
    expected_tables = {
        "products",
        "knowledge_documents",
        "knowledge_chunks",
        "inquiries",
        "quotes",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


def test_products_table_columns_and_constraints() -> None:
    table = Base.metadata.tables["products"]
    required_cols = {
        "id",
        "owner_id",
        "sku",
        "name_en",
        "name_zh",
        "specs",
        "moq_tiers",
        "pcs_per_carton",
        "carton_cbm",
        "carton_weight_kg",
        "hs_code",
        "embedding",
        "created_at",
        "updated_at",
    }
    assert required_cols.issubset(set(table.columns.keys()))
    assert table.columns["sku"].unique is True
    assert table.columns["owner_id"].index is True


def test_quotes_and_knowledge_foreign_keys() -> None:
    chunks_table = Base.metadata.tables["knowledge_chunks"]
    chunk_fks = {fk.target_fullname: fk.ondelete for fk in chunks_table.foreign_keys}
    assert chunk_fks.get("knowledge_documents.id") == "CASCADE"

    quotes_table = Base.metadata.tables["quotes"]
    quote_fks = {fk.target_fullname: fk.ondelete for fk in quotes_table.foreign_keys}
    assert quote_fks.get("inquiries.id") == "CASCADE"
    assert quotes_table.columns["quote_no"].unique is True
