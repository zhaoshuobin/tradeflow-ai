import { requestJson } from "@/api/http";
import type {
  KnowledgeDocument,
  KnowledgeDocumentListResponse,
  KnowledgeSearchResponse,
} from "@/types/knowledge";

export function listKnowledgeDocuments(): Promise<KnowledgeDocumentListResponse> {
  return requestJson<KnowledgeDocumentListResponse>("/knowledge/documents", {
    method: "GET",
  });
}

export function uploadKnowledgeDocument(file: File): Promise<KnowledgeDocument> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson<KnowledgeDocument>("/knowledge/upload", {
    method: "POST",
    body: formData,
  });
}

export function deleteKnowledgeDocument(documentId: string): Promise<void> {
  return requestJson<void>(`/knowledge/${documentId}`, {
    method: "DELETE",
  });
}

export function searchKnowledge(
  query: string,
  topK = 5,
): Promise<KnowledgeSearchResponse> {
  const params = new URLSearchParams({
    q: query.trim(),
    top_k: String(topK),
  });
  return requestJson<KnowledgeSearchResponse>(
    `/knowledge/search?${params.toString()}`,
    { method: "GET" },
  );
}
