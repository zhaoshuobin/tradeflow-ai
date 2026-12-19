import { requestJson } from "@/api/http";
import { buildLlmHeaders } from "@/api/llmConfig";
import { streamPostSse } from "@/api/sse";
import { getAuthToken } from "@/api/token";
import type {
  CitationItem,
  DoneEventData,
  ErrorEventData,
  InquiryListResponse,
  InquiryRecord,
  InquiryStatus,
  IntentEventData,
  QuoteDraftEventData,
  QuoteRecord,
  QuoteUpdatePayload,
  ReplyTone,
  TextDeltaEventData,
  ToolCallEventData,
  ToolResultEventData,
} from "@/types/workbench";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export interface AnalyzeCallbacks {
  onIntent?: (data: IntentEventData) => void;
  onToolCall?: (data: ToolCallEventData) => void;
  onToolResult?: (data: ToolResultEventData) => void;
  onQuoteDraft?: (data: QuoteDraftEventData) => void;
  onCitations?: (data: CitationItem[]) => void;
  onTextDelta?: (data: TextDeltaEventData) => void;
  onDone?: (data: DoneEventData) => void;
  onError?: (data: ErrorEventData) => void;
}

export async function streamAnalyzeInquiry(
  payload: {
    raw_email: string;
    tone: ReplyTone;
    inquiry_id?: string | null;
  },
  callbacks: AnalyzeCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  await streamPostSse({
    url: `${API_BASE}/inquiries/analyze`,
    body: {
      raw_email: payload.raw_email,
      tone: payload.tone,
      ...(payload.inquiry_id ? { inquiry_id: payload.inquiry_id } : {}),
    },
    headers: buildLlmHeaders(),
    signal,
    onEvent: (frame) => {
      try {
        const parsed: unknown = JSON.parse(frame.data);
        switch (frame.event) {
          case "intent":
            callbacks.onIntent?.(parsed as IntentEventData);
            break;
          case "tool_call":
            callbacks.onToolCall?.(parsed as ToolCallEventData);
            break;
          case "tool_result":
            callbacks.onToolResult?.(parsed as ToolResultEventData);
            break;
          case "quote_draft":
            callbacks.onQuoteDraft?.(parsed as QuoteDraftEventData);
            break;
          case "citations":
            callbacks.onCitations?.(parsed as CitationItem[]);
            break;
          case "text_delta":
            callbacks.onTextDelta?.(parsed as TextDeltaEventData);
            break;
          case "done":
            callbacks.onDone?.(parsed as DoneEventData);
            break;
          case "error":
            callbacks.onError?.(parsed as ErrorEventData);
            break;
          default:
            break;
        }
      } catch {
        callbacks.onError?.({
          message: `Failed to parse SSE payload for event '${frame.event}'`,
        });
      }
    },
  });
}

export function listInquiries(params?: {
  status?: InquiryStatus;
  limit?: number;
}): Promise<InquiryListResponse> {
  const search = new URLSearchParams();
  if (params?.status) search.set("status", params.status);
  if (typeof params?.limit === "number") search.set("limit", String(params.limit));
  const qs = search.toString();
  return requestJson<InquiryListResponse>(qs ? `/inquiries?${qs}` : "/inquiries", {
    method: "GET",
  });
}

export function getInquiry(inquiryId: string): Promise<InquiryRecord> {
  return requestJson<InquiryRecord>(`/inquiries/${inquiryId}`, { method: "GET" });
}

export function updateInquiry(
  inquiryId: string,
  payload: {
    customer_name?: string;
    customer_email?: string | null;
    status?: InquiryStatus;
    reply_draft?: string;
  },
): Promise<InquiryRecord> {
  return requestJson<InquiryRecord>(`/inquiries/${inquiryId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function updateQuote(
  quoteId: string,
  payload: QuoteUpdatePayload,
): Promise<QuoteRecord> {
  return requestJson<QuoteRecord>(`/quotes/${quoteId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function getQuotePdfUrl(quoteId: string): string {
  const token = getAuthToken();
  const base = `${API_BASE}/quotes/${quoteId}/pdf`;
  return token ? `${base}?token=${encodeURIComponent(token)}` : base;
}
