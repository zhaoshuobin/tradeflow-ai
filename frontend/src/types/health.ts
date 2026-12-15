export interface HealthResponse {
  status: string;
  service: string;
}

export type ConnectionState = "checking" | "connected" | "disconnected";
