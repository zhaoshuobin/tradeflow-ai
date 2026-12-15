import { defineStore } from "pinia";
import { ref } from "vue";

import { fetchHealth } from "@/api/health";
import type { ConnectionState } from "@/types/health";

export const useAppStore = defineStore("app", () => {
  const connectionState = ref<ConnectionState>("checking");
  const serviceName = ref<string>("");
  const lastCheckedAt = ref<string | null>(null);
  const errorMessage = ref<string | null>(null);

  async function checkBackendHealth(): Promise<void> {
    connectionState.value = "checking";
    errorMessage.value = null;

    try {
      const result = await fetchHealth();
      if (result.status === "ok") {
        connectionState.value = "connected";
        serviceName.value = result.service;
      } else {
        connectionState.value = "disconnected";
        errorMessage.value = `Unexpected status: ${result.status}`;
      }
    } catch (err: unknown) {
      connectionState.value = "disconnected";
      errorMessage.value =
        err instanceof Error ? err.message : "Failed to reach backend API";
    } finally {
      lastCheckedAt.value = new Date().toLocaleTimeString();
    }
  }

  return {
    connectionState,
    serviceName,
    lastCheckedAt,
    errorMessage,
    checkBackendHealth,
  };
});
