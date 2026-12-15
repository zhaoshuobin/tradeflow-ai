import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys
import time
from typing import Any

from sqlalchemy import delete, select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import AsyncSessionLocal, engine
from app.models.knowledge import KnowledgeDocument
from app.models.product import Product
from app.services import agent_tools, pricing_engine, rag_service
from app.services.embedding_service import is_embedding_configured
from app.services.pricing_engine import QuoteLineInput, QuoteProductSpec
from app.services.rerank_service import is_rerank_configured

EVAL_OWNER_ID = "eval_runner"
DEMO_OWNER_ID = "demo_user"
DATASET_PATH = Path(__file__).resolve().parent / "dataset.json"
REPORT_PATH = Path(__file__).resolve().parent / "latest_report.md"


@dataclass
class EvalSummary:
    pricing_passed: int
    pricing_total: int
    product_recall_at_3: float
    product_mrr: float
    rag_recall_at_3: float
    rag_page_acc_at_1: float
    rag_mrr: float
    avg_rag_latency_ms: float
    embedding_enabled: bool
    rerank_enabled: bool


def load_dataset() -> dict[str, Any]:
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))


async def run_evaluation(write_report: bool = True) -> EvalSummary:
    dataset = load_dataset()

    async with AsyncSessionLocal() as session:
        # 1. Deterministic Pricing Accuracy Eval (against live seeded catalog)
        products = list(
            (await session.scalars(select(Product).where(Product.owner_id == DEMO_OWNER_ID))).all()
        )
        catalog = {p.sku: QuoteProductSpec.from_orm_product(p) for p in products}

        pricing_cases = dataset["pricing_cases"]
        pricing_passed = 0
        for case in pricing_cases:
            lines = [
                QuoteLineInput(sku=item["sku"], qty=int(item["qty"]))
                for item in case["items"]
            ]
            extra_fee = (
                Decimal(str(case["extra_fee"]))
                if case.get("extra_fee") is not None
                else None
            )
            result = pricing_engine.calculate_quote(
                lines=lines,
                product_catalog=catalog,
                incoterm=case["incoterm"],
                currency=case["currency"],
                exchange_rate=Decimal(str(case["exchange_rate"])),
                extra_fee=extra_fee,
            )
            ok = (
                result.total_amount == Decimal(str(case["expected_total_amount"]))
                and result.total_cartons == int(case["expected_total_cartons"])
                and any(i.below_moq for i in result.items) == bool(case["expected_below_moq"])
            )
            if ok:
                pricing_passed += 1

        # 2. Product Catalog Retrieval Eval (Recall@3 & MRR)
        prod_cases = dataset["product_retrieval_cases"]
        prod_hits = 0
        prod_rr_sum = 0.0
        for case in prod_cases:
            res = await agent_tools.execute_agent_tool(
                db=session,
                owner_id=DEMO_OWNER_ID,
                tool_name="search_products",
                raw_arguments={"query": case["query"], "limit": 3},
            )
            returned_skus = [p["sku"] for p in res.output.get("products", [])]
            if case["expected_sku"] in returned_skus:
                prod_hits += 1
                rank = returned_skus.index(case["expected_sku"]) + 1
                prod_rr_sum += 1.0 / rank

        product_recall_at_3 = prod_hits / len(prod_cases) if prod_cases else 0.0
        product_mrr = prod_rr_sum / len(prod_cases) if prod_cases else 0.0

        # 3. RAG Hybrid Search (+ optional Rerank) Eval in isolated eval_runner tenant
        corpus = dataset["rag_corpus"]
        rag_cases = dataset["rag_retrieval_cases"]
        rag_hits = 0
        rag_page_top1 = 0
        rag_rr_sum = 0.0
        latencies_ms: list[float] = []

        try:
            await session.execute(
                delete(KnowledgeDocument).where(KnowledgeDocument.owner_id == EVAL_OWNER_ID)
            )
            await session.commit()

            doc = await rag_service.create_document_record(
                db=session,
                owner_id=EVAL_OWNER_ID,
                filename=corpus["filename"],
                file_type="md",
            )
            combined_md = "\n---page---\n".join(corpus["pages"]).encode("utf-8")
            await rag_service.process_document_ingestion(
                document_id=doc.id,
                file_bytes=combined_md,
                file_type="md",
            )

            for case in rag_cases:
                t0 = time.perf_counter()
                hits = await rag_service.hybrid_search(
                    db=session,
                    owner_id=EVAL_OWNER_ID,
                    query=case["query"],
                    top_k=3,
                )
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)

                matched_rank: int | None = None
                for rank, hit in enumerate(hits, start=1):
                    if (
                        hit.page_number == int(case["expected_page"])
                        and case["expected_keyword"].lower() in hit.content.lower()
                    ):
                        matched_rank = rank
                        break

                if matched_rank is not None:
                    rag_hits += 1
                    rag_rr_sum += 1.0 / matched_rank
                    if matched_rank == 1:
                        rag_page_top1 += 1
        finally:
            await session.execute(
                delete(KnowledgeDocument).where(KnowledgeDocument.owner_id == EVAL_OWNER_ID)
            )
            await session.commit()

    rag_recall_at_3 = rag_hits / len(rag_cases) if rag_cases else 0.0
    rag_page_acc_at_1 = rag_page_top1 / len(rag_cases) if rag_cases else 0.0
    rag_mrr = rag_rr_sum / len(rag_cases) if rag_cases else 0.0
    avg_rag_latency_ms = sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0

    summary = EvalSummary(
        pricing_passed=pricing_passed,
        pricing_total=len(pricing_cases),
        product_recall_at_3=round(product_recall_at_3, 4),
        product_mrr=round(product_mrr, 4),
        rag_recall_at_3=round(rag_recall_at_3, 4),
        rag_page_acc_at_1=round(rag_page_acc_at_1, 4),
        rag_mrr=round(rag_mrr, 4),
        avg_rag_latency_ms=round(avg_rag_latency_ms, 2),
        embedding_enabled=is_embedding_configured(),
        rerank_enabled=is_rerank_configured(),
    )

    if write_report:
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        mode_str = (
            "pgvector HNSW + Keyword RRF + Cross-Encoder Rerank"
            if summary.embedding_enabled and summary.rerank_enabled
            else "pgvector HNSW + Keyword RRF"
            if summary.embedding_enabled
            else "Keyword RRF (Offline Local Mode)"
        )
        report_md = (
            f"# TradeFlow AI Offline Evaluation Report\n\n"
            f"- **Run Timestamp**: {now_str}\n"
            f"- **Retrieval Mode**: {mode_str}\n\n"
            f"| Benchmark Dimension | Cases | Score | Metric |\n"
            f"| :--- | :---: | :---: | :--- |\n"
            f"| Deterministic Pricing Engine | {summary.pricing_total} | "
            f"**{summary.pricing_passed}/{summary.pricing_total} ({summary.pricing_passed / summary.pricing_total * 100:.1f}%)** | Exact Amount / Cartons / MOQ Match |\n"
            f"| Product Catalog Retrieval | {len(prod_cases)} | "
            f"**Recall@3 {summary.product_recall_at_3 * 100:.1f}% / MRR {summary.product_mrr:.3f}** | Multilingual SKU Lookup |\n"
            f"| RAG Hybrid Search & Page Grounding | {len(rag_cases)} | "
            f"**Recall@3 {summary.rag_recall_at_3 * 100:.1f}% / Page@1 {summary.rag_page_acc_at_1 * 100:.1f}% / MRR {summary.rag_mrr:.3f}** | Avg Latency `{summary.avg_rag_latency_ms:.1f} ms` |\n"
        )
        REPORT_PATH.write_text(report_md, encoding="utf-8")

    return summary


async def main() -> None:
    try:
        summary = await run_evaluation(write_report=True)
    finally:
        await engine.dispose()

    print(REPORT_PATH.read_text(encoding="utf-8"))
    if summary.pricing_passed != summary.pricing_total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
