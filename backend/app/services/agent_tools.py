from dataclasses import dataclass, field
from decimal import Decimal
import json
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import String, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.services import pricing_engine, rag_service
from app.services.embedding_service import embed_text
from app.services.pricing_engine import (
    QuoteCalculationResult,
    QuoteLineInput,
    QuoteProductSpec,
)


class SearchProductsArgs(BaseModel):
    query: str = Field(
        ...,
        min_length=1,
        description="Product keywords, SKU, wattage, or specs to search in the catalog.",
    )
    limit: int = Field(default=5, ge=1, le=20, description="Maximum matching SKUs to return.")


class CalculateQuoteItemArg(BaseModel):
    sku: str = Field(..., min_length=1, description="Exact product SKU from search_products.")
    qty: int = Field(..., ge=1, description="Requested order quantity in pieces.")


class CalculateQuoteArgs(BaseModel):
    items: list[CalculateQuoteItemArg] = Field(
        ...,
        min_length=1,
        description="List of SKU and quantity pairs to quote.",
    )
    incoterm: Literal["EXW", "FOB", "CIF"] = Field(
        default="FOB",
        description="Trade term: EXW, FOB, or CIF.",
    )
    destination_port: str | None = Field(
        default=None,
        description="Destination or loading port name if mentioned in the inquiry.",
    )
    currency: str = Field(default="USD", min_length=3, max_length=8)
    exchange_rate: Decimal = Field(default=Decimal("1.0000"), gt=0)
    extra_fee: Decimal | None = Field(default=None, ge=0)


class SearchKnowledgeArgs(BaseModel):
    query: str = Field(
        ...,
        min_length=1,
        description="Question or keywords about certifications, lead time, OEM, warranty, or export FAQ.",
    )
    top_k: int = Field(default=4, ge=1, le=10, description="Number of knowledge chunks to retrieve.")


AGENT_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Search the company's foreign-trade product catalog by keywords, SKU, wattage, "
                "or specifications to find exact SKUs, MOQ tiers, and carton packaging."
            ),
            "parameters": SearchProductsArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_quote",
            "description": (
                "Deterministically calculate unit prices (by MOQ tier), subtotals, cartons (ceil), "
                "total CBM, total gross weight, incoterm fees, and total quotation amount in Python. "
                "ALWAYS call this tool instead of calculating prices yourself."
            ),
            "parameters": CalculateQuoteArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": (
                "Search the enterprise RAG knowledge base (PDF/Markdown catalogs, certificates, "
                "lead times, OEM policies, shipping FAQs) and return grounded snippets with page numbers."
            ),
            "parameters": SearchKnowledgeArgs.model_json_schema(),
        },
    },
]


@dataclass
class ToolExecutionResult:
    tool: str
    ok: bool
    summary: str
    output: dict[str, Any]
    quote_calculation: QuoteCalculationResult | None = None
    destination_port: str | None = None
    citations: list[dict[str, Any]] = field(default_factory=list)

    def to_llm_message(self) -> str:
        return json.dumps(self.output, ensure_ascii=False, default=str)


async def _run_search_products(
    db: AsyncSession,
    owner_id: str,
    args: SearchProductsArgs,
) -> ToolExecutionResult:
    tokens = rag_service.tokenize_query(args.query)
    matched_by_id: dict[Any, Product] = {}
    ordered_ids: list[Any] = []

    # 1. Semantic vector match if embedding API is configured
    query_vec = await embed_text(args.query)
    if query_vec is not None:
        vec_stmt = (
            select(Product)
            .where(Product.owner_id == owner_id, Product.embedding.is_not(None))
            .order_by(Product.embedding.cosine_distance(query_vec).asc())
            .limit(args.limit)
        )
        for product in (await db.scalars(vec_stmt)).all():
            matched_by_id[product.id] = product
            ordered_ids.append(product.id)

    # 2. Keyword match across SKU, English/Chinese name, specs JSON, and HS code
    if tokens:
        conditions = []
        for tok in tokens:
            pat = f"%{tok}%"
            conditions.extend(
                [
                    Product.sku.ilike(pat),
                    Product.name_en.ilike(pat),
                    Product.name_zh.ilike(pat),
                    cast(Product.specs, String).ilike(pat),
                    Product.hs_code.ilike(pat),
                ]
            )
        kw_stmt = select(Product).where(Product.owner_id == owner_id, or_(*conditions))
        kw_candidates = list((await db.scalars(kw_stmt)).all())

        scored_kw: list[tuple[int, Product]] = []
        for p in kw_candidates:
            haystack = f"{p.sku} {p.name_en} {p.name_zh} {json.dumps(p.specs or {}, ensure_ascii=False)}".lower()
            score = sum(1 for tok in tokens if tok.lower() in haystack)
            if args.query.strip().lower() in haystack:
                score += 3
            scored_kw.append((score, p))
        scored_kw.sort(key=lambda item: (-item[0], item[1].sku))

        for _, p in scored_kw[: args.limit]:
            if p.id not in matched_by_id:
                matched_by_id[p.id] = p
                ordered_ids.append(p.id)

    results = [matched_by_id[pid] for pid in ordered_ids[: args.limit]]
    if not results:
        return ToolExecutionResult(
            tool="search_products",
            ok=True,
            summary=f"未匹配到与「{args.query}」相关的产品",
            output={
                "found": 0,
                "products": [],
                "hint": "Try broader keywords such as wattage (50W, 150W, 1000W) or category (LED, floodlight, solar, power station).",
            },
        )

    skus = [p.sku for p in results]
    return ToolExecutionResult(
        tool="search_products",
        ok=True,
        summary=f"匹配到 {len(results)} 款产品：{', '.join(skus)}",
        output={
            "found": len(results),
            "products": [
                {
                    "sku": p.sku,
                    "name_en": p.name_en,
                    "name_zh": p.name_zh,
                    "specs": p.specs,
                    "moq_tiers": p.moq_tiers,
                    "pcs_per_carton": p.pcs_per_carton,
                    "carton_cbm": float(p.carton_cbm),
                    "carton_weight_kg": float(p.carton_weight_kg),
                    "hs_code": p.hs_code,
                }
                for p in results
            ],
        },
    )


async def _run_calculate_quote(
    db: AsyncSession,
    owner_id: str,
    args: CalculateQuoteArgs,
) -> ToolExecutionResult:
    requested_skus = [item.sku.strip() for item in args.items]
    stmt = select(Product).where(
        Product.owner_id == owner_id,
        Product.sku.in_(requested_skus),
    )
    products = list((await db.scalars(stmt)).all())
    catalog = {p.sku: QuoteProductSpec.from_orm_product(p) for p in products}

    missing = [sku for sku in requested_skus if sku not in catalog]
    if missing:
        return ToolExecutionResult(
            tool="calculate_quote",
            ok=False,
            summary=f"报价失败：未找到 SKU {', '.join(missing)}",
            output={
                "error": f"Unknown SKU(s): {', '.join(missing)}. Call search_products first to obtain exact SKUs.",
            },
        )

    try:
        calc = pricing_engine.calculate_quote(
            lines=[QuoteLineInput(sku=i.sku.strip(), qty=i.qty) for i in args.items],
            product_catalog=catalog,
            incoterm=args.incoterm,
            currency=args.currency,
            exchange_rate=args.exchange_rate,
            extra_fee=args.extra_fee,
        )
    except (ValueError, KeyError) as exc:
        return ToolExecutionResult(
            tool="calculate_quote",
            ok=False,
            summary=f"报价参数校验失败：{exc}",
            output={"error": str(exc)},
        )

    return ToolExecutionResult(
        tool="calculate_quote",
        ok=True,
        summary=(
            f"已算价（{calc.incoterm}）：总额 {calc.currency} {calc.total_amount:.2f}，"
            f"共 {calc.total_cartons} 箱 / {calc.total_cbm:.4f} CBM / {calc.total_weight_kg:.2f} kg"
        ),
        output={
            "incoterm": calc.incoterm,
            "destination_port": args.destination_port,
            "currency": calc.currency,
            "exchange_rate": float(calc.exchange_rate),
            "items": [item.to_quote_item_dict() for item in calc.items],
            "items_subtotal": float(calc.items_subtotal),
            "extra_fee": float(calc.extra_fee),
            "total_amount": float(calc.total_amount),
            "total_cartons": calc.total_cartons,
            "total_cbm": float(calc.total_cbm),
            "total_weight_kg": float(calc.total_weight_kg),
            "warnings": calc.warnings,
        },
        quote_calculation=calc,
        destination_port=args.destination_port,
    )


async def _run_search_knowledge_base(
    db: AsyncSession,
    owner_id: str,
    args: SearchKnowledgeArgs,
) -> ToolExecutionResult:
    hits = await rag_service.hybrid_search(
        db=db,
        owner_id=owner_id,
        query=args.query,
        top_k=args.top_k,
    )
    if not hits:
        return ToolExecutionResult(
            tool="search_knowledge_base",
            ok=True,
            summary=f"知识库中未检索到与「{args.query}」匹配的文档片段",
            output={"found": 0, "chunks": []},
            citations=[],
        )

    citations = [
        {
            "doc_name": h.doc_name,
            "page_number": h.page_number,
            "snippet": h.snippet,
        }
        for h in hits
    ]
    return ToolExecutionResult(
        tool="search_knowledge_base",
        ok=True,
        summary=f"命中 {len(hits)} 条知识库片段（来源：{hits[0].doc_name} 第 {hits[0].page_number} 页等）",
        output={
            "found": len(hits),
            "chunks": [
                {
                    "doc_name": h.doc_name,
                    "page_number": h.page_number,
                    "content": h.content,
                    "rrf_score": h.rrf_score,
                }
                for h in hits
            ],
        },
        citations=citations,
    )


async def execute_agent_tool(
    db: AsyncSession,
    owner_id: str,
    tool_name: str,
    raw_arguments: str | dict[str, Any],
) -> ToolExecutionResult:
    """Validate tool arguments with Pydantic v2 and dispatch to the matching tool."""
    if isinstance(raw_arguments, str):
        try:
            parsed_args = json.loads(raw_arguments) if raw_arguments.strip() else {}
        except json.JSONDecodeError as exc:
            return ToolExecutionResult(
                tool=tool_name,
                ok=False,
                summary=f"工具参数 JSON 解析失败：{exc.msg}",
                output={"error": f"Invalid JSON arguments for {tool_name}: {exc.msg}"},
            )
    else:
        parsed_args = raw_arguments

    if not isinstance(parsed_args, dict):
        return ToolExecutionResult(
            tool=tool_name,
            ok=False,
            summary="工具参数必须为 JSON 对象",
            output={"error": f"Arguments for {tool_name} must be a JSON object."},
        )

    try:
        if tool_name == "search_products":
            args = SearchProductsArgs.model_validate(parsed_args)
            return await _run_search_products(db, owner_id, args)
        if tool_name == "calculate_quote":
            args = CalculateQuoteArgs.model_validate(parsed_args)
            return await _run_calculate_quote(db, owner_id, args)
        if tool_name == "search_knowledge_base":
            args = SearchKnowledgeArgs.model_validate(parsed_args)
            return await _run_search_knowledge_base(db, owner_id, args)
    except ValidationError as exc:
        friendly = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        )
        return ToolExecutionResult(
            tool=tool_name,
            ok=False,
            summary=f"参数校验未通过：{friendly}",
            output={"error": f"Validation error for {tool_name}: {friendly}"},
        )

    return ToolExecutionResult(
        tool=tool_name,
        ok=False,
        summary=f"未知工具：{tool_name}",
        output={
            "error": (
                f"Unknown tool '{tool_name}'. Available tools: "
                "search_products, calculate_quote, search_knowledge_base."
            )
        },
    )
