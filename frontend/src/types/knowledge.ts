export type DocumentStatus = "pending" | "processing" | "ready" | "failed";

export interface KnowledgeDocument {
  id: string;
  owner_id: string;
  filename: string;
  file_type: string;
  status: DocumentStatus;
  chunk_count: number;
  error_msg: string | null;
  created_at: string;
}

export interface KnowledgeDocumentListResponse {
  items: KnowledgeDocument[];
  total: number;
}

export interface KnowledgeSearchHit {
  chunk_id: string;
  document_id: string;
  doc_name: string;
  page_number: number;
  content: string;
  snippet: string;
  rrf_score: number;
  rerank_score: number | null;
  vector_rank: number | null;
  keyword_rank: number | null;
}

export interface KnowledgeSearchResponse {
  query: string;
  hits: KnowledgeSearchHit[];
}
