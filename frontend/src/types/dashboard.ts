export interface DashboardStats {
  total_inquiries: number;
  status_counts: Record<string, number>;
  avg_latency_ms: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
  estimated_cost_cny: number;
  total_quotes: number;
  total_quote_amount: number;
}
