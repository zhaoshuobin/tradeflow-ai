import asyncio
from decimal import Decimal
from pathlib import Path
import sys
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

# Allow running both `python -m scripts.seed_data` and `python scripts/seed_data.py`
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import AsyncSessionLocal, engine
from app.models import Inquiry, KnowledgeChunk, KnowledgeDocument, Product
from app.services.embedding_service import embed_texts
from app.services.rag_service import (
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    EMBEDDING_BATCH_SIZE,
    parse_and_chunk_document,
)

DEMO_OWNER_ID = "demo_user"
SEED_DOCS_DIR = Path(__file__).resolve().parent / "seed_docs"
SEED_KNOWLEDGE_FILES: tuple[str, ...] = (
    "Certifications_and_Compliance_Guide.md",
    "Lead_Time_OEM_and_Samples_Policy.md",
    "Payment_Warranty_and_Incoterms.md",
)

SEED_PRODUCTS: list[dict[str, Any]] = [
    {
        "sku": "LED-WP-50W",
        "name_en": "50W IP66 Waterproof Outdoor LED Floodlight",
        "name_zh": "50W IP66 户外防水 LED 投光灯",
        "specs": {
            "power": "50W",
            "luminous_flux": "6500lm",
            "ip_rating": "IP66",
            "cct": "5000K / 6500K",
            "cert": ["CE", "RoHS", "EMC"],
            "warranty": "3 Years",
        },
        "moq_tiers": [
            {"min_qty": 100, "unit_price_usd": 12.50},
            {"min_qty": 500, "unit_price_usd": 10.20},
            {"min_qty": 1000, "unit_price_usd": 9.10},
        ],
        "pcs_per_carton": 20,
        "carton_cbm": Decimal("0.0480"),
        "carton_weight_kg": Decimal("18.50"),
        "hs_code": "9405429000",
    },
    {
        "sku": "LED-WP-100W",
        "name_en": "100W IP66 Heavy-Duty Outdoor LED Floodlight",
        "name_zh": "100W IP66 户外重载防水 LED 投光灯",
        "specs": {
            "power": "100W",
            "luminous_flux": "13500lm",
            "ip_rating": "IP66",
            "cct": "5000K / 6000K",
            "cert": ["CE", "RoHS", "TUV"],
            "warranty": "5 Years",
        },
        "moq_tiers": [
            {"min_qty": 50, "unit_price_usd": 22.80},
            {"min_qty": 300, "unit_price_usd": 19.50},
            {"min_qty": 1000, "unit_price_usd": 17.60},
        ],
        "pcs_per_carton": 10,
        "carton_cbm": Decimal("0.0560"),
        "carton_weight_kg": Decimal("19.80"),
        "hs_code": "9405429000",
    },
    {
        "sku": "LED-HB-150W",
        "name_en": "150W UFO Industrial LED High Bay Light",
        "name_zh": "150W UFO 工业 LED 工矿灯",
        "specs": {
            "power": "150W",
            "luminous_flux": "22500lm",
            "ip_rating": "IP65",
            "dimming": "0-10V Dimmable",
            "cert": ["CE", "RoHS", "UL", "DLC"],
            "warranty": "5 Years",
        },
        "moq_tiers": [
            {"min_qty": 50, "unit_price_usd": 36.00},
            {"min_qty": 200, "unit_price_usd": 31.50},
            {"min_qty": 500, "unit_price_usd": 28.40},
        ],
        "pcs_per_carton": 4,
        "carton_cbm": Decimal("0.0620"),
        "carton_weight_kg": Decimal("13.20"),
        "hs_code": "9405429000",
    },
    {
        "sku": "LED-SL-60W",
        "name_en": "60W All-in-One Solar LED Street Light",
        "name_zh": "60W 一体化太阳能 LED 路灯",
        "specs": {
            "power": "60W",
            "battery": "LiFePO4 12.8V 36Ah (2000+ cycles)",
            "ip_rating": "IP66",
            "sensor": "Microwave Motion + Dusk-to-Dawn",
            "cert": ["CE", "RoHS", "UN38.3"],
            "warranty": "3 Years",
        },
        "moq_tiers": [
            {"min_qty": 50, "unit_price_usd": 58.00},
            {"min_qty": 200, "unit_price_usd": 51.00},
            {"min_qty": 500, "unit_price_usd": 46.50},
        ],
        "pcs_per_carton": 2,
        "carton_cbm": Decimal("0.0750"),
        "carton_weight_kg": Decimal("16.40"),
        "hs_code": "9405410000",
    },
    {
        "sku": "LED-TP-40W",
        "name_en": "40W 1200mm IP66 LED Tri-Proof Batten Light",
        "name_zh": "40W 1.2米 IP66 LED 三防支架灯",
        "specs": {
            "power": "40W",
            "length": "1200mm",
            "luminous_flux": "5200lm",
            "ip_rating": "IP66 / IK08",
            "cert": ["CE", "RoHS", "ENEC"],
            "warranty": "5 Years",
        },
        "moq_tiers": [
            {"min_qty": 100, "unit_price_usd": 14.80},
            {"min_qty": 500, "unit_price_usd": 12.60},
            {"min_qty": 2000, "unit_price_usd": 11.20},
        ],
        "pcs_per_carton": 12,
        "carton_cbm": Decimal("0.0540"),
        "carton_weight_kg": Decimal("15.60"),
        "hs_code": "9405429000",
    },
    {
        "sku": "PPS-500W-LFP",
        "name_en": "500W 512Wh LiFePO4 Portable Power Station",
        "name_zh": "500W 512Wh 磷酸铁锂便携储能电源",
        "specs": {
            "output_power": "500W Pure Sine Wave",
            "capacity": "512Wh LiFePO4 (3000+ cycles)",
            "ac_plug": "EU / US / UK Optional",
            "cert": ["CE", "RoHS", "UN38.3", "MSDS"],
            "warranty": "2 Years",
        },
        "moq_tiers": [
            {"min_qty": 20, "unit_price_usd": 168.00},
            {"min_qty": 100, "unit_price_usd": 149.00},
            {"min_qty": 300, "unit_price_usd": 136.00},
        ],
        "pcs_per_carton": 2,
        "carton_cbm": Decimal("0.0580"),
        "carton_weight_kg": Decimal("15.00"),
        "hs_code": "8507600090",
    },
    {
        "sku": "PPS-1000W-LFP",
        "name_en": "1000W 1024Wh LiFePO4 Portable Power Station",
        "name_zh": "1000W 1024Wh 磷酸铁锂便携储能电源",
        "specs": {
            "output_power": "1000W (Peak 2000W) Pure Sine Wave",
            "capacity": "1024Wh LiFePO4 (3500+ cycles)",
            "ac_plug": "EU Schuko / US / UK Optional",
            "fast_charge": "0-80% in 60 mins",
            "cert": ["CE", "RoHS", "UN38.3", "MSDS", "UL2743"],
            "warranty": "3 Years",
        },
        "moq_tiers": [
            {"min_qty": 20, "unit_price_usd": 295.00},
            {"min_qty": 100, "unit_price_usd": 265.00},
            {"min_qty": 300, "unit_price_usd": 242.00},
        ],
        "pcs_per_carton": 1,
        "carton_cbm": Decimal("0.0490"),
        "carton_weight_kg": Decimal("13.80"),
        "hs_code": "8507600090",
    },
    {
        "sku": "PPS-2000W-LFP",
        "name_en": "2000W 2048Wh Heavy-Duty LiFePO4 Power Station",
        "name_zh": "2000W 2048Wh 大功率磷酸铁锂储能电源",
        "specs": {
            "output_power": "2000W (Peak 4000W) Pure Sine Wave",
            "capacity": "2048Wh LiFePO4 (4000+ cycles)",
            "ups": "<15ms Home Backup UPS",
            "cert": ["CE", "RoHS", "UN38.3", "MSDS", "UL2743"],
            "warranty": "5 Years",
        },
        "moq_tiers": [
            {"min_qty": 10, "unit_price_usd": 540.00},
            {"min_qty": 50, "unit_price_usd": 495.00},
            {"min_qty": 200, "unit_price_usd": 460.00},
        ],
        "pcs_per_carton": 1,
        "carton_cbm": Decimal("0.0820"),
        "carton_weight_kg": Decimal("24.50"),
        "hs_code": "8507600090",
    },
    {
        "sku": "SOL-100W-FOLD",
        "name_en": "100W Monocrystalline Foldable Solar Panel",
        "name_zh": "100W 单晶硅便携折叠太阳能板",
        "specs": {
            "power": "100W",
            "efficiency": "23.4% Monocrystalline ETFE",
            "ip_rating": "IP67 Waterproof",
            "connector": "MC4 + Anderson + XT60",
            "cert": ["CE", "RoHS", "FCC"],
            "warranty": "2 Years",
        },
        "moq_tiers": [
            {"min_qty": 50, "unit_price_usd": 62.00},
            {"min_qty": 100, "unit_price_usd": 55.00},
            {"min_qty": 500, "unit_price_usd": 48.50},
        ],
        "pcs_per_carton": 5,
        "carton_cbm": Decimal("0.0680"),
        "carton_weight_kg": Decimal("21.00"),
        "hs_code": "8541430000",
    },
    {
        "sku": "SOL-200W-FOLD",
        "name_en": "200W IP67 High-Efficiency Foldable Solar Panel",
        "name_zh": "200W IP67 高效便携折叠太阳能板",
        "specs": {
            "power": "200W",
            "efficiency": "23.6% Monocrystalline ETFE",
            "ip_rating": "IP67 Waterproof",
            "connector": "MC4 + XT60",
            "cert": ["CE", "RoHS", "FCC", "TUV"],
            "warranty": "3 Years",
        },
        "moq_tiers": [
            {"min_qty": 30, "unit_price_usd": 118.00},
            {"min_qty": 100, "unit_price_usd": 104.00},
            {"min_qty": 300, "unit_price_usd": 94.00},
        ],
        "pcs_per_carton": 4,
        "carton_cbm": Decimal("0.0880"),
        "carton_weight_kg": Decimal("28.40"),
        "hs_code": "8541430000",
    },
]

SEED_INQUIRIES: list[dict[str, Any]] = [
    {
        "customer_name": "James Whitaker (BrightGrid UK Ltd.)",
        "customer_email": "j.whitaker@brightgrid-uk.co.uk",
        "detected_lang": "English",
        "status": "pending",
        "raw_email": (
            "Subject: RFQ - Outdoor LED Floodlights & Industrial High Bay Lights (FOB Shenzhen)\n\n"
            "Hi Sales Team,\n\n"
            "We are an electrical wholesale distributor based in Manchester, UK. "
            "We are sourcing for a warehouse and outdoor yard retrofit project starting next quarter "
            "and would like your best FOB Shenzhen quotation for the following items:\n\n"
            "1. 50W IP66 Waterproof Outdoor LED Floodlight (5000K) - 500 pcs\n"
            "2. 150W UFO LED High Bay Light (0-10V dimmable) - 200 pcs\n\n"
            "Could you please confirm:\n"
            "- Do both models carry valid CE and RoHS certificates?\n"
            "- Total carton count, CBM, and gross weight for sea freight planning.\n"
            "- Current production lead time for this quantity.\n\n"
            "Best regards,\n"
            "James Whitaker\n"
            "Procurement Manager, BrightGrid UK Ltd."
        ),
    },
    {
        "customer_name": "Carlos Mendoza (SolEnergia Iberica S.L.)",
        "customer_email": "cmendoza@solenergia-iberica.es",
        "detected_lang": "Spanish",
        "status": "pending",
        "raw_email": (
            "Asunto: Solicitud de cotización - Estaciones de energía 1000W y paneles solares 100W (CIF Valencia)\n\n"
            "Estimado equipo comercial,\n\n"
            "Somos distribuidores de energía portátil en España y estamos preparando nuestro pedido "
            "de primavera. Necesitamos una cotización formal en condiciones CIF Valencia para:\n\n"
            "- 100 unidades de Estación de Energía Portátil LiFePO4 1000W (1024Wh) con enchufe europeo (Schuko)\n"
            "- 100 unidades de Panel Solar Plegable 100W resistente al agua\n\n"
            "Por favor indíquennos también:\n"
            "1. ¿Cuentan con certificación UN38.3 y MSDS para transporte marítimo de baterías?\n"
            "2. ¿Cuál es el plazo de entrega y si aceptan serigrafía de nuestro logotipo OEM para 100 unidades?\n\n"
            "Quedamos atentos a su pronta respuesta.\n"
            "Saludos cordiales,\n"
            "Carlos Mendoza\n"
            "SolEnergia Iberica S.L."
        ),
    },
    {
        "customer_name": "Lukas Weber (NordLicht Kommunaltechnik GmbH)",
        "customer_email": "l.weber@nordlicht-gmbh.de",
        "detected_lang": "German",
        "status": "pending",
        "raw_email": (
            "Betreff: Preisanfrage - 300 Stk. 60W All-in-One Solar-Straßenleuchten (FOB Ningbo)\n\n"
            "Sehr geehrte Damen und Herren,\n\n"
            "wir sind ein kommunaler Lichttechnik-Importeur in Hamburg und suchen einen zuverlässigen "
            "Lieferanten für ein Parkplatz-Beleuchtungsprojekt.\n\n"
            "Bitte erstellen Sie uns ein verbindliches Angebot (FOB Ningbo oder EXW) für:\n"
            "- 300 Stück 60W All-in-One Solar LED Straßenleuchte (IP66, Bewegungsmelder)\n\n"
            "Zusätzlich benötigen wir folgende Informationen:\n"
            "- Welche Lebensdauer (Ladezyklen) hat der verbaute LiFePO4-Akku?\n"
            "- Wie hoch sind Gesamtvolumen (CBM) und Bruttogewicht?\n"
            "- Können Sie vorab 2 Muster per Luftfracht nach Hamburg liefern?\n\n"
            "Mit freundlichen Grüßen,\n"
            "Lukas Weber\n"
            "Einkaufsleitung, NordLicht Kommunaltechnik GmbH"
        ),
    },
]


async def seed_database(session: AsyncSession) -> dict[str, int]:
    inserted_products = 0
    for item in SEED_PRODUCTS:
        existing = await session.scalar(
            select(Product).where(Product.sku == item["sku"])
        )
        if existing is None:
            session.add(Product(owner_id=DEMO_OWNER_ID, **item))
            inserted_products += 1

    inserted_inquiries = 0
    for item in SEED_INQUIRIES:
        existing = await session.scalar(
            select(Inquiry).where(
                Inquiry.owner_id == DEMO_OWNER_ID,
                Inquiry.customer_email == item["customer_email"],
            )
        )
        if existing is None:
            session.add(Inquiry(owner_id=DEMO_OWNER_ID, **item))
            inserted_inquiries += 1

    inserted_docs = 0
    for filename in SEED_KNOWLEDGE_FILES:
        doc_path = SEED_DOCS_DIR / filename
        if not doc_path.exists():
            continue
        existing_doc = await session.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.owner_id == DEMO_OWNER_ID,
                KnowledgeDocument.filename == filename,
            )
        )
        if existing_doc is not None:
            continue

        file_bytes = doc_path.read_bytes()
        parsed_chunks = parse_and_chunk_document(
            file_bytes=file_bytes,
            file_type="md",
            chunk_size=DEFAULT_CHUNK_SIZE,
            overlap=DEFAULT_CHUNK_OVERLAP,
        )
        all_embeddings: list[list[float] | None] = []
        for offset in range(0, len(parsed_chunks), EMBEDDING_BATCH_SIZE):
            batch_texts = [
                c.content for c in parsed_chunks[offset : offset + EMBEDDING_BATCH_SIZE]
            ]
            batch_vectors = await embed_texts(batch_texts)
            if batch_vectors and len(batch_vectors) == len(batch_texts):
                all_embeddings.extend(batch_vectors)
            else:
                all_embeddings.extend([None] * len(batch_texts))

        doc = KnowledgeDocument(
            owner_id=DEMO_OWNER_ID,
            filename=filename,
            file_type="md",
            status="ready",
            chunk_count=len(parsed_chunks),
            error_msg=None,
        )
        session.add(doc)
        await session.flush()

        for chunk, vector in zip(parsed_chunks, all_embeddings):
            session.add(
                KnowledgeChunk(
                    document_id=doc.id,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    embedding=vector,
                )
            )
        inserted_docs += 1

    await session.commit()

    total_products = await session.scalar(
        select(func.count(Product.id)).where(Product.owner_id == DEMO_OWNER_ID)
    )
    total_inquiries = await session.scalar(
        select(func.count(Inquiry.id)).where(Inquiry.owner_id == DEMO_OWNER_ID)
    )
    total_docs = await session.scalar(
        select(func.count(KnowledgeDocument.id)).where(
            KnowledgeDocument.owner_id == DEMO_OWNER_ID
        )
    )

    return {
        "inserted_products": inserted_products,
        "inserted_inquiries": inserted_inquiries,
        "inserted_docs": inserted_docs,
        "total_products": int(total_products or 0),
        "total_inquiries": int(total_inquiries or 0),
        "total_docs": int(total_docs or 0),
    }


async def main() -> None:
    async with AsyncSessionLocal() as session:
        stats = await seed_database(session)
    await engine.dispose()
    print(
        f"Seed completed: +{stats['inserted_products']} products "
        f"(total: {stats['total_products']}), "
        f"+{stats['inserted_inquiries']} inquiries "
        f"(total: {stats['total_inquiries']}), "
        f"+{stats['inserted_docs']} docs "
        f"(total: {stats['total_docs']})."
    )


if __name__ == "__main__":
    asyncio.run(main())
