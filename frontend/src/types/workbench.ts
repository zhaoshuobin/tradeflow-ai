export type ReplyTone = "formal" | "friendly" | "negotiate";

export type InquiryStatus = "pending" | "quoted" | "following" | "won" | "lost";

export type Incoterm = "EXW" | "FOB" | "CIF";

export interface ParsedIntentItem {
  query: string;
  qty: number;
}

export interface ParsedIntent {
  incoterm?: string | null;
  destination_port?: string | null;
  urgency?: string | null;
  items?: ParsedIntentItem[];
  questions?: string[];
  missing_info?: string[];
}

export interface IntentEventData {
  inquiry_id: string;
  detected_lang: string;
  translated_zh: string;
  parsed_intent: ParsedIntent;
}

export interface ToolCallEventData {
  step: number;
  tool: string;
  args: Record<string, unknown>;
}

export interface ToolResultEventData {
  step: number;
  tool: string;
  summary: string;
}

export interface QuoteLineItem {
  sku: string;
  name_en: string;
  qty: number;
  unit_price: number;
  subtotal: number;
  cartons: number;
  cbm: number;
  weight_kg: number;
}

export interface QuoteDraftEventData {
  quote_id: string;
  quote_no: string;
  incoterm: Incoterm;
  destination_port: string | null;
  currency: string;
  exchange_rate: number;
  extra_fee: number;
  items: QuoteLineItem[];
  total_amount: number;
  total_cbm: number;
  total_weight_kg: number;
}

export interface CitationItem {
  doc_name: string;
  page_number: number;
  snippet: string;
}

export interface TextDeltaEventData {
  content: string;
}

export interface TokenUsage {
  prompt_tokens: number;
  completion_tokens: number;
  latency_ms: number;
}

export interface DoneEventData {
  token_usage: TokenUsage;
}

export interface ErrorEventData {
  message: string;
}

export interface QuoteRecord {
  id: string;
  inquiry_id: string;
  quote_no: string;
  incoterm: Incoterm;
  destination_port: string | null;
  currency: string;
  exchange_rate: string;
  items: QuoteLineItem[];
  extra_fee: string;
  total_amount: string;
  total_cbm: string;
  total_weight_kg: string;
  created_at: string;
  updated_at: string;
}

export interface InquiryRecord {
  id: string;
  owner_id: string;
  customer_name: string;
  customer_email: string | null;
  raw_email: string;
  detected_lang: string | null;
  translated_zh: string | null;
  parsed_intent: ParsedIntent | null;
  status: InquiryStatus;
  reply_draft: string | null;
  citations: CitationItem[];
  token_usage: TokenUsage | null;
  created_at: string;
  updated_at: string;
  latest_quote: QuoteRecord | null;
}

export interface InquiryListResponse {
  items: InquiryRecord[];
  total: number;
}

export interface QuoteUpdatePayload {
  incoterm?: Incoterm;
  destination_port?: string | null;
  currency?: string;
  exchange_rate?: number;
  extra_fee?: number;
  items?: Array<{
    sku: string;
    qty: number;
    unit_price?: number;
  }>;
}

export interface ToolTraceStep {
  step: number;
  tool: string;
  args: Record<string, unknown>;
  summary?: string;
  status: "running" | "done";
}
