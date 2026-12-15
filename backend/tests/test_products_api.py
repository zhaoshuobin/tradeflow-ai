from collections.abc import AsyncGenerator
import uuid

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete

from app.core.database import AsyncSessionLocal, engine
from app.core.security import create_access_token
from app.main import app
from app.models.product import Product
from app.services import product_service

AUTH_HEADERS = {"Authorization": f"Bearer {create_access_token('demo_user')}"}


@pytest.fixture(autouse=True)
async def cleanup_test_products() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Product).where(Product.sku.like("TEST-%")))
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_list_and_search_seeded_products() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        list_resp = await client.get("/api/v1/products")
        assert list_resp.status_code == 200
        data = list_resp.json()
        assert data["total"] >= 10
        assert len(data["items"]) >= 10

        search_resp = await client.get("/api/v1/products", params={"q": "LED-WP-50W"})
        assert search_resp.status_code == 200
        search_data = search_resp.json()
        assert search_data["total"] == 1
        assert search_data["items"][0]["sku"] == "LED-WP-50W"


@pytest.mark.asyncio
async def test_product_crud_and_mocked_embedding_writeback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        return [[0.01] * 1024 for _ in texts]

    monkeypatch.setattr(product_service, "embed_texts", fake_embed_texts)

    sku = f"TEST-{uuid.uuid4().hex[:8].upper()}"
    create_payload = {
        "sku": sku,
        "name_en": "Test 80W Outdoor Solar Floodlight",
        "name_zh": "测试 80W 户外太阳能投光灯",
        "specs": {"power": "80W", "ip_rating": "IP66"},
        "moq_tiers": [
            {"min_qty": 500, "unit_price_usd": 14.5},
            {"min_qty": 100, "unit_price_usd": 18.0},
        ],
        "pcs_per_carton": 10,
        "carton_cbm": "0.0520",
        "carton_weight_kg": "16.50",
        "hs_code": "9405410000",
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        create_resp = await client.post("/api/v1/products", json=create_payload)
        assert create_resp.status_code == 201
        created = create_resp.json()
        product_id = created["id"]
        assert created["sku"] == sku
        assert created["owner_id"] == "demo_user"
        # MOQ tiers should be auto-sorted ascending by min_qty
        assert [t["min_qty"] for t in created["moq_tiers"]] == [100, 500]

        # Duplicate SKU should fail with 409 Conflict
        dup_resp = await client.post("/api/v1/products", json=create_payload)
        assert dup_resp.status_code == 409

        # Background embedding task ran with mocked 1024-dim vector
        get_resp = await client.get(f"/api/v1/products/{product_id}")
        assert get_resp.status_code == 200
        fetched = get_resp.json()
        assert fetched["has_embedding"] is True

        # Update product
        update_resp = await client.put(
            f"/api/v1/products/{product_id}",
            json={"name_zh": "测试 80W 升级版投光灯", "pcs_per_carton": 12},
        )
        assert update_resp.status_code == 200
        updated = update_resp.json()
        assert updated["name_zh"] == "测试 80W 升级版投光灯"
        assert updated["pcs_per_carton"] == 12

        # Delete product
        delete_resp = await client.delete(f"/api/v1/products/{product_id}")
        assert delete_resp.status_code == 204

        missing_resp = await client.get(f"/api/v1/products/{product_id}")
        assert missing_resp.status_code == 404


@pytest.mark.asyncio
async def test_import_products_csv_upsert_and_error_handling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        return [[0.02] * 1024 for _ in texts]

    monkeypatch.setattr(product_service, "embed_texts", fake_embed_texts)

    sku1 = f"TEST-CSV-{uuid.uuid4().hex[:6].upper()}"
    sku2 = f"TEST-CSV-{uuid.uuid4().hex[:6].upper()}"
    csv_content = (
        "sku,name_en,name_zh,specs,moq_tiers,pcs_per_carton,carton_cbm,carton_weight_kg,hs_code\n"
        f'{sku1},Test LED Strip 20W,测试20W灯带,"{{""power"": ""20W""}}",100:6.5;500:5.2,50,0.0320,12.40,9405429000\n'
        f'{sku2},Test Solar Bank,测试太阳能充,"{{""capacity"": ""300Wh""}}","[{{""min_qty"": 50, ""unit_price_usd"": 99.0}}]",4,0.0450,14.20,8507600090\n'
        "TEST-BAD-ROW,Broken Item,坏数据,{},100:10.0,0,0.04,10.0,9405429000\n"
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        first_resp = await client.post(
            "/api/v1/products/import",
            files={"file": ("products.csv", csv_content.encode("utf-8"), "text/csv")},
        )
        assert first_resp.status_code == 200
        first_result = first_resp.json()
        assert first_result["created"] == 2
        assert first_result["updated"] == 0
        assert first_result["failed"] == 1
        assert first_result["errors"][0]["row"] == 4

        # Re-importing the same CSV should update the 2 valid rows instead of duplicating
        second_resp = await client.post(
            "/api/v1/products/import",
            files={"file": ("products.csv", csv_content.encode("utf-8"), "text/csv")},
        )
        assert second_resp.status_code == 200
        second_result = second_resp.json()
        assert second_result["created"] == 0
        assert second_result["updated"] == 2
        assert second_result["failed"] == 1

        # Verify embedding was populated for imported SKU
        check_resp = await client.get("/api/v1/products", params={"q": sku1})
        assert check_resp.status_code == 200
        items = check_resp.json()["items"]
        assert len(items) == 1
        assert items[0]["has_embedding"] is True
