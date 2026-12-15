from pydantic import BaseModel


class DashboardStatsResponse(BaseModel):
    total_inquiries: int
    status_counts: dict[str, int]
    avg_latency_ms: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    estimated_cost_cny: float
    total_quotes: int
    total_quote_amount: float
