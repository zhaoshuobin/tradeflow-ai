from collections.abc import AsyncGenerator
from decimal import Decimal
import uuid

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete

from app.core.database import AsyncSessionLocal, engine
from app.core.security import create_access_token
from app.main import app
from app.models.inquiry import Inquiry
from app.models.quote import Quote
from app.services import pdf_service

AUTH_HEADERS = {"Authorization": f"Bearer {create_access_token('demo_user')}"}


@pytest.fixture(autouse=True)
async def cleanup_pdf_test_data() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(Inquiry).where(Inquiry.raw_email.like("%TEST_PDF_MARKER%"))
        )
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_render_html_and_export_quote_pdf() -> None:
    quote_no = f"QT-TEST-{uuid.uuid4().hex[:6].upper()}"
    async with AsyncSessionLocal() as session:
        inquiry = Inquiry(
            owner_id="demo_user",
            customer_name="BrightGrid UK Ltd.",
            customer_email="buyer@brightgrid.co.uk",
            raw_email="TEST_PDF_MARKER sample email",
            status="quoted",
        )
        session.add(inquiry)
        await session.flush()

        quote = Quote(
            inquiry_id=inquiry.id,
            quote_no=quote_no,
            incoterm="FOB",
            destination_port="Shenzhen",
            currency="USD",
            exchange_rate=Decimal("1.0000"),
            items=[
                {
                    "sku": "LED-WP-50W",
                    "name_en": "50W IP66 Waterproof Outdoor LED Floodlight",
                    "qty": 500,
                    "unit_price": 10.20,
                    "subtotal": 5100.00,
                    "cartons": 25,
                    "cbm": 1.2000,
                    "weight_kg": 462.50,
                }
            ],
            extra_fee=Decimal("350.00"),
            total_amount=Decimal("5450.00"),
            total_cbm=Decimal("1.2000"),
            total_weight_kg=Decimal("462.50"),
        )
        session.add(quote)
        await session.commit()
        quote_id = quote.id

        # Verify Jinja2 HTML template renders cleanly with all fields
        html = pdf_service.render_quotation_html(quote)
        assert quote_no in html
        assert "LED-WP-50W" in html
        assert "5450.00" in html

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=AUTH_HEADERS) as client:
        resp = await client.get(f"/api/v1/quotes/{quote_id}/pdf")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/pdf"
        assert quote_no in resp.headers.get("content-disposition", "")
        assert resp.content.startswith(b"%PDF-")
        assert len(resp.content) > 200
