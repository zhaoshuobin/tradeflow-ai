import { defineStore } from "pinia";
import { computed, ref } from "vue";

import * as authApi from "@/api/auth";
import { clearAuthToken, getAuthToken, setAuthToken } from "@/api/token";
import type { AuthUser, LoginPayload, RegisterPayload } from "@/types/auth";

export const useAuthStore = defineStore("auth", () => {
  const token = ref<string | null>(getAuthToken());
  const user = ref<AuthUser | null>(null);
  const loading = ref<boolean>(false);
  const error = ref<string | null>(null);

  const isAuthenticated = computed(() => Boolean(token.value));

  function applySession(accessToken: string, authUser: AuthUser): void {
    token.value = accessToken;
    user.value = authUser;
    setAuthToken(accessToken);
  }

  function logout(): void {
    token.value = null;
    user.value = null;
    clearAuthToken();
  }

  async function hydrate(): Promise<void> {
    if (!token.value) return;
    try {
      user.value = await authApi.fetchMe();
    } catch {
      logout();
    }
  }

  async function loginAsDemo(): Promise<void> {
    loading.value = true;
    error.value = null;
    try {
      const resp = await authApi.demoLogin();
      applySession(resp.access_token, resp.user);
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "演示账号登录失败";
      throw err;
    } finally {
      loading.value = false;
    }
  }

  async function login(payload: LoginPayload): Promise<void> {
    loading.value = true;
    error.value = null;
    try {
      const resp = await authApi.login(payload);
      applySession(resp.access_token, resp.user);
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "登录失败，请检查账号或密码";
      throw err;
    } finally {
      loading.value = false;
    }
  }

  async function register(payload: RegisterPayload): Promise<void> {
    loading.value = true;
    error.value = null;
    try {
      const resp = await authApi.register(payload);
      applySession(resp.access_token, resp.user);
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "注册失败";
      throw err;
    } finally {
      loading.value = false;
    }
  }

  return {
    token,
    user,
    loading,
    error,
    isAuthenticated,
    hydrate,
    loginAsDemo,
    login,
    register,
    logout,
  };
});
