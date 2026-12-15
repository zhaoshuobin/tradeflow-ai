import { defineStore } from "pinia";
import { ref } from "vue";

import * as knowledgeApi from "@/api/knowledge";
import type { KnowledgeDocument, KnowledgeSearchHit } from "@/types/knowledge";

export const useKnowledgeStore = defineStore("knowledge", () => {
  const documents = ref<KnowledgeDocument[]>([]);
  const total = ref<number>(0);
  const loading = ref<boolean>(false);
  const uploading = ref<boolean>(false);
  const error = ref<string | null>(null);

  const searchHits = ref<KnowledgeSearchHit[]>([]);
  const searching = ref<boolean>(false);
  const searchError = ref<string | null>(null);
  const lastQuery = ref<string>("");

  let pollTimer: number | null = null;

  function stopPolling(): void {
    if (pollTimer !== null) {
      window.clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  function syncPolling(): void {
    const hasActive = documents.value.some(
      (doc) => doc.status === "pending" || doc.status === "processing",
    );
    if (hasActive && pollTimer === null) {
      pollTimer = window.setInterval(() => {
        void fetchDocuments(true);
      }, 2000);
    } else if (!hasActive) {
      stopPolling();
    }
  }

  async function fetchDocuments(silent = false): Promise<void> {
    if (!silent) {
      loading.value = true;
    }
    error.value = null;
    try {
      const response = await knowledgeApi.listKnowledgeDocuments();
      documents.value = response.items;
      total.value = response.total;
      syncPolling();
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "加载知识库文档失败";
    } finally {
      if (!silent) {
        loading.value = false;
      }
    }
  }

  async function uploadDocument(file: File): Promise<KnowledgeDocument> {
    uploading.value = true;
    error.value = null;
    try {
      const created = await knowledgeApi.uploadKnowledgeDocument(file);
      await fetchDocuments(true);
      return created;
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "上传文档失败";
      throw err;
    } finally {
      uploading.value = false;
    }
  }

  async function removeDocument(documentId: string): Promise<void> {
    error.value = null;
    try {
      await knowledgeApi.deleteKnowledgeDocument(documentId);
      await fetchDocuments(true);
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "删除文档失败";
      throw err;
    }
  }

  async function runHybridSearch(query: string, topK = 5): Promise<void> {
    const trimmed = query.trim();
    if (!trimmed) {
      searchHits.value = [];
      lastQuery.value = "";
      return;
    }
    searching.value = true;
    searchError.value = null;
    lastQuery.value = trimmed;
    try {
      const response = await knowledgeApi.searchKnowledge(trimmed, topK);
      searchHits.value = response.hits;
    } catch (err: unknown) {
      searchError.value = err instanceof Error ? err.message : "混合检索失败";
    } finally {
      searching.value = false;
    }
  }

  return {
    documents,
    total,
    loading,
    uploading,
    error,
    searchHits,
    searching,
    searchError,
    lastQuery,
    fetchDocuments,
    uploadDocument,
    removeDocument,
    runHybridSearch,
    stopPolling,
  };
});
