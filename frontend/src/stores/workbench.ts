import { defineStore } from "pinia";
import { ref } from "vue";

import * as inquiriesApi from "@/api/inquiries";
import type {
  CitationItem,
  Incoterm,
  ParsedIntent,
  QuoteDraftEventData,
  QuoteLineItem,
  ReplyTone,
  TokenUsage,
  ToolTraceStep,
} from "@/types/workbench";

export interface SampleInquiryPreset {
  id: string;
  label: string;
  langBadge: string;
  email: string;
}

export const SAMPLE_INQUIRY_PRESETS: SampleInquiryPreset[] = [
  {
    id: "en-led",
    label: "英语 · LED 投光灯+工矿灯",
    langBadge: "EN",
    email:
      "Subject: RFQ - Outdoor LED Floodlights & Industrial High Bay Lights (FOB Shenzhen)\n\n" +
      "Hi Sales Team,\n\n" +
      "We are an electrical wholesale distributor based in Manchester, UK. " +
      "Please send us your best FOB Shenzhen quotation for:\n" +
      "1. 50W IP66 Waterproof Outdoor LED Floodlight (5000K) - 500 pcs\n" +
      "2. 150W UFO LED High Bay Light (0-10V dimmable) - 200 pcs\n\n" +
      "Please confirm CE/RoHS certificates, total cartons, CBM, gross weight, and lead time.\n\n" +
      "Best regards,\nJames Whitaker\nBrightGrid UK Ltd.",
  },
  {
    id: "es-power",
    label: "西语 · 1000W储能+太阳能板",
    langBadge: "ES",
    email:
      "Asunto: Solicitud de cotización - Estaciones de energía 1000W y paneles solares 100W (CIF Valencia)\n\n" +
      "Estimado equipo comercial,\n\n" +
      "Somos distribuidores de energía portátil en España. Necesitamos una cotización CIF Valencia para:\n" +
      "- 100 unidades de Estación de Energía Portátil LiFePO4 1000W (1024Wh) con enchufe europeo\n" +
      "- 100 unidades de Panel Solar Plegable 100W resistente al agua\n\n" +
      "¿Cuentan con certificación UN38.3 y MSDS? ¿Cuál es el plazo de entrega y MOQ para OEM?\n\n" +
      "Saludos cordiales,\nCarlos Mendoza\nSolEnergia Iberica S.L.",
  },
  {
    id: "de-solar",
    label: "德语 · 60W 太阳能路灯",
    langBadge: "DE",
    email:
      "Betreff: Preisanfrage - 300 Stk. 60W All-in-One Solar-Straßenleuchten (FOB Ningbo)\n\n" +
      "Sehr geehrte Damen und Herren,\n\n" +
      "bitte erstellen Sie uns ein verbindliches Angebot (FOB Ningbo) für:\n" +
      "- 300 Stück 60W All-in-One Solar LED Straßenleuchte (IP66, Bewegungsmelder)\n\n" +
      "Bitte teilen Sie uns Gesamtvolumen (CBM), Bruttogewicht sowie die Lieferzeit für 2 Muster mit.\n\n" +
      "Mit freundlichen Grüßen,\nLukas Weber\nNordLicht Kommunaltechnik GmbH",
  },
];

export const useWorkbenchStore = defineStore("workbench", () => {
  const inquiryId = ref<string | null>(null);
  const rawEmail = ref<string>("");
  const tone = ref<ReplyTone>("formal");

  const detectedLang = ref<string | null>(null);
  const translatedZh = ref<string>("");
  const parsedIntent = ref<ParsedIntent | null>(null);

  const toolSteps = ref<ToolTraceStep[]>([]);
  const quoteDraft = ref<QuoteDraftEventData | null>(null);
  const citations = ref<CitationItem[]>([]);
  const replyDraft = ref<string>("");
  const tokenUsage = ref<TokenUsage | null>(null);

  const analyzing = ref<boolean>(false);
  const savingQuote = ref<boolean>(false);
  const savingReply = ref<boolean>(false);
  const error = ref<string | null>(null);

  let activeController: AbortController | null = null;

  function applyPreset(presetId: string): void {
    const found = SAMPLE_INQUIRY_PRESETS.find((p) => p.id === presetId);
    if (!found) return;
    inquiryId.value = null;
    rawEmail.value = found.email;
    error.value = null;
  }

  function cancelAnalysis(): void {
    if (activeController) {
      activeController.abort();
      activeController = null;
    }
    analyzing.value = false;
  }

  async function startAnalysis(reuseInquiryId = false): Promise<void> {
    if (!rawEmail.value.trim()) {
      error.value = "请先粘贴外语询盘邮件，或点击上方快捷示例按钮。";
      return;
    }

    cancelAnalysis();
    error.value = null;
    analyzing.value = true;
    toolSteps.value = [];
    citations.value = [];
    replyDraft.value = "";
    tokenUsage.value = null;

    if (!reuseInquiryId) {
      inquiryId.value = null;
      detectedLang.value = null;
      translatedZh.value = "";
      parsedIntent.value = null;
      quoteDraft.value = null;
    }

    activeController = new AbortController();

    try {
      await inquiriesApi.streamAnalyzeInquiry(
        {
          raw_email: rawEmail.value,
          tone: tone.value,
          inquiry_id: reuseInquiryId ? inquiryId.value : null,
        },
        {
          onIntent: (data) => {
            inquiryId.value = data.inquiry_id;
            detectedLang.value = data.detected_lang;
            translatedZh.value = data.translated_zh;
            parsedIntent.value = data.parsed_intent;
          },
          onToolCall: (data) => {
            toolSteps.value.push({
              step: data.step,
              tool: data.tool,
              args: data.args,
              status: "running",
            });
          },
          onToolResult: (data) => {
            const target = toolSteps.value.find((s) => s.step === data.step);
            if (target) {
              target.summary = data.summary;
              target.status = "done";
            } else {
              toolSteps.value.push({
                step: data.step,
                tool: data.tool,
                args: {},
                summary: data.summary,
                status: "done",
              });
            }
          },
          onQuoteDraft: (data) => {
            quoteDraft.value = data;
          },
          onCitations: (data) => {
            citations.value = data;
          },
          onTextDelta: (data) => {
            replyDraft.value += data.content;
          },
          onDone: (data) => {
            tokenUsage.value = data.token_usage;
          },
          onError: (data) => {
            error.value = data.message;
          },
        },
        activeController.signal,
      );
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === "AbortError") {
        // User cancelled cleanly
      } else {
        error.value = err instanceof Error ? err.message : "SSE 流式分析失败";
      }
    } finally {
      analyzing.value = false;
      activeController = null;
    }
  }

  async function loadInquiryById(id: string): Promise<void> {
    cancelAnalysis();
    error.value = null;
    try {
      const record = await inquiriesApi.getInquiry(id);
      inquiryId.value = record.id;
      rawEmail.value = record.raw_email;
      detectedLang.value = record.detected_lang;
      translatedZh.value = record.translated_zh ?? "";
      parsedIntent.value = record.parsed_intent;
      replyDraft.value = record.reply_draft ?? "";
      citations.value = record.citations ?? [];
      tokenUsage.value = record.token_usage;
      toolSteps.value = [];

      if (record.latest_quote) {
        const q = record.latest_quote;
        quoteDraft.value = {
          quote_id: q.id,
          quote_no: q.quote_no,
          incoterm: q.incoterm,
          destination_port: q.destination_port,
          currency: q.currency,
          exchange_rate: Number(q.exchange_rate),
          extra_fee: Number(q.extra_fee),
          items: q.items,
          total_amount: Number(q.total_amount),
          total_cbm: Number(q.total_cbm),
          total_weight_kg: Number(q.total_weight_kg),
        };
      } else {
        quoteDraft.value = null;
      }
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "加载历史询盘失败";
    }
  }

  async function recalculateQuote(payload: {
    incoterm: Incoterm;
    extra_fee: number;
    items: QuoteLineItem[];
  }): Promise<void> {
    if (!quoteDraft.value) return;
    savingQuote.value = true;
    error.value = null;
    try {
      const updated = await inquiriesApi.updateQuote(quoteDraft.value.quote_id, {
        incoterm: payload.incoterm,
        extra_fee: payload.extra_fee,
        items: payload.items.map((item) => ({
          sku: item.sku,
          qty: item.qty,
          unit_price: item.unit_price,
        })),
      });
      quoteDraft.value = {
        quote_id: updated.id,
        quote_no: updated.quote_no,
        incoterm: updated.incoterm,
        destination_port: updated.destination_port,
        currency: updated.currency,
        exchange_rate: Number(updated.exchange_rate),
        extra_fee: Number(updated.extra_fee),
        items: updated.items,
        total_amount: Number(updated.total_amount),
        total_cbm: Number(updated.total_cbm),
        total_weight_kg: Number(updated.total_weight_kg),
      };
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "重算报价单失败";
    } finally {
      savingQuote.value = false;
    }
  }

  async function saveReplyDraft(): Promise<void> {
    if (!inquiryId.value) return;
    savingReply.value = true;
    error.value = null;
    try {
      await inquiriesApi.updateInquiry(inquiryId.value, {
        reply_draft: replyDraft.value,
      });
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "保存回复草稿失败";
    } finally {
      savingReply.value = false;
    }
  }

  return {
    inquiryId,
    rawEmail,
    tone,
    detectedLang,
    translatedZh,
    parsedIntent,
    toolSteps,
    quoteDraft,
    citations,
    replyDraft,
    tokenUsage,
    analyzing,
    savingQuote,
    savingReply,
    error,
    applyPreset,
    cancelAnalysis,
    startAnalysis,
    loadInquiryById,
    recalculateQuote,
    saveReplyDraft,
  };
});
