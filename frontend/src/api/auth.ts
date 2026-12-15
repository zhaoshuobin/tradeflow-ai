import { requestJson } from "@/api/http";
import type {
  AuthTokenResponse,
  AuthUser,
  LoginPayload,
  RegisterPayload,
} from "@/types/auth";

export function login(payload: LoginPayload): Promise<AuthTokenResponse> {
  return requestJson<AuthTokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function register(payload: RegisterPayload): Promise<AuthTokenResponse> {
  return requestJson<AuthTokenResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function demoLogin(): Promise<AuthTokenResponse> {
  return requestJson<AuthTokenResponse>("/auth/demo-login", {
    method: "POST",
  });
}

export function fetchMe(): Promise<AuthUser> {
  return requestJson<AuthUser>("/auth/me", { method: "GET" });
}
