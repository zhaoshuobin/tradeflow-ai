import { requestJson } from "@/api/http";
import type { DashboardStats } from "@/types/dashboard";

export function fetchDashboardStats(): Promise<DashboardStats> {
  return requestJson<DashboardStats>("/dashboard/stats", { method: "GET" });
}
