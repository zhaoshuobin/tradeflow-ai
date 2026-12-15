import { requestJson } from "@/api/http";
import type { HealthResponse } from "@/types/health";

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health", { method: "GET" });
}
