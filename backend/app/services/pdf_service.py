from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.models.quote import Quote

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"

_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)

DEFAULT_COMPANY_INFO = {
    "name": "TradeFlow Industrial Export Co., Ltd.",
    "address": "Room 1802, Hi-Tech Industrial Park, Nanshan District, Shenzhen, China",
    "email": "sales@tradeflow-export.com",
    "phone": "+86-755-8800-6688",
}


def render_quotation_html(quote: Quote) -> str:
    issue_dt = quote.created_at or datetime.now(timezone.utc)
    valid_dt = issue_dt + timedelta(days=15)

    items = quote.items or []
    total_cartons = sum(int(item.get("cartons", 0)) for item in items)
    items_subtotal = sum(float(item.get("subtotal", 0.0)) for item in items)

    buyer_name = "Valued International Buyer"
    buyer_email = None
    if getattr(quote, "inquiry", None) is not None:
        if quote.inquiry.customer_name:
            buyer_name = quote.inquiry.customer_name
        buyer_email = quote.inquiry.customer_email

    template = _jinja_env.get_template("quotation.html")
    return template.render(
        company=DEFAULT_COMPANY_INFO,
        quote=quote,
        issue_date=issue_dt.strftime("%Y-%m-%d"),
        valid_until=valid_dt.strftime("%Y-%m-%d"),
        buyer_name=buyer_name,
        buyer_email=buyer_email,
        total_cartons=total_cartons,
        items_subtotal=items_subtotal,
    )


def _fallback_minimal_pdf(quote: Quote) -> bytes:
    """Pure-Python PDF 1.4 fallback when native GTK/Pango DLLs for WeasyPrint are absent on Windows."""
    items = quote.items or []
    total_cartons = sum(int(item.get("cartons", 0)) for item in items)
    lines = [
        "TRADEFLOW INDUSTRIAL EXPORT CO., LTD.",
        "COMMERCIAL QUOTATION",
        f"Quote No: {quote.quote_no}    Term: {quote.incoterm} {quote.destination_port or ''}",
        f"Currency: {quote.currency}    Exchange Rate: {float(quote.exchange_rate):.4f}",
        "-" * 72,
    ]
    for item in items:
        lines.append(
            f"{item['sku']} | {str(item['name_en'])[:28]} | "
            f"Qty: {item['qty']} | Unit: {float(item['unit_price']):.2f} | "
            f"Sub: {float(item['subtotal']):.2f}"
        )
    lines.extend(
        [
            "-" * 72,
            f"Extra / Freight Fee: {quote.currency} {float(quote.extra_fee):.2f}",
            f"GRAND TOTAL: {quote.currency} {float(quote.total_amount):.2f}",
            f"Logistics: {total_cartons} ctns | {float(quote.total_cbm):.4f} CBM | {float(quote.total_weight_kg):.2f} kg",
            "Payment: 30% T/T deposit, 70% balance against copy of B/L. Valid 15 days.",
        ]
    )

    stream_ops = ["BT", "/F1 10 Tf", "45 760 Td", "15 TL"]
    for idx, line in enumerate(lines):
        safe = (
            line.encode("latin-1", errors="replace")
            .decode("latin-1")
            .replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )
        stream_ops.append(f"({safe}) Tj" if idx == 0 else f"T* ({safe}) Tj")
    stream_ops.append("ET")
    stream_bytes = "\n".join(stream_ops).encode("latin-1")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [4 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            b"4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    header = b"%PDF-1.4\n"
    offsets: list[int] = []
    body = bytearray()
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        body.extend(obj)
        pos += len(obj)

    xref_pos = pos
    xref = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode("latin-1"))
    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("latin-1")
    return header + bytes(body) + b"".join(xref) + trailer


def generate_quotation_pdf(quote: Quote) -> bytes:
    """Render quotation.html via Jinja2 and convert to PDF with WeasyPrint."""
    rendered_html = render_quotation_html(quote)
    try:
        from weasyprint import HTML  # type: ignore[import-untyped]

        pdf_bytes: Any = HTML(string=rendered_html).write_pdf()
        return bytes(pdf_bytes)
    except OSError as exc:
        logger.warning(
            "WeasyPrint native GTK/Pango libraries unavailable (%s); using built-in PDF fallback.",
            exc,
        )
        return _fallback_minimal_pdf(quote)
