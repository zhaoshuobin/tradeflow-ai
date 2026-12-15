from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import CurrentUser, DbSession
from app.models.inquiry import Inquiry
from app.schemas.dashboard import DashboardStatsResponse

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

# DeepSeek V3 reference pricing in CNY per 1M tokens (2 CNY input / 8 CNY output)
INPUT_PRICE_CNY_PER_1M = 2.0
OUTPUT_PRICE_CNY_PER_1M = 8.0


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_dashboard_stats(
    current_user: CurrentUser,
    db: DbSession,
) -> DashboardStatsResponse:
    stmt = (
        select(Inquiry)
        .options(selectinload(Inquiry.quotes))
        .where(Inquiry.owner_id == current_user)
    )
    inquiries = list((await db.scalars(stmt)).all())

    status_counts: dict[str, int] = {
        "pending": 0,
        "quoted": 0,
        "following": 0,
        "won": 0,
        "lost": 0,
    }
    latencies: list[int] = []
    total_prompt = 0
    total_completion = 0
    total_quotes = 0
    total_quote_amount = 0.0

    for inq in inquiries:
        status_counts[inq.status] = status_counts.get(inq.status, 0) + 1
        usage = inq.token_usage or {}
        if isinstance(usage, dict):
            p_tok = int(usage.get("prompt_tokens") or 0)
            c_tok = int(usage.get("completion_tokens") or 0)
            lat = int(usage.get("latency_ms") or 0)
            total_prompt += p_tok
            total_completion += c_tok
            if lat > 0:
                latencies.append(lat)

        if inq.quotes:
            latest = max(inq.quotes, key=lambda q: q.created_at)
            total_quotes += 1
            total_quote_amount += float(latest.total_amount)

    avg_latency_ms = int(sum(latencies) / len(latencies)) if latencies else 0
    estimated_cost_cny = round(
        (total_prompt / 1_000_000) * INPUT_PRICE_CNY_PER_1M
        + (total_completion / 1_000_000) * OUTPUT_PRICE_CNY_PER_1M,
        4,
    )

    return DashboardStatsResponse(
        total_inquiries=len(inquiries),
        status_counts=status_counts,
        avg_latency_ms=avg_latency_ms,
        total_prompt_tokens=total_prompt,
        total_completion_tokens=total_completion,
        total_tokens=total_prompt + total_completion,
        estimated_cost_cny=estimated_cost_cny,
        total_quotes=total_quotes,
        total_quote_amount=round(total_quote_amount, 2),
    )
