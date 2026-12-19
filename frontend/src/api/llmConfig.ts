import { reactive } from "vue";

const LLM_CONFIG_STORAGE_KEY = "tradeflow_byok_llm_config";

export interface LlmPreset {
  id: string;
  label: string;
  baseUrl: string;
  model: string;
}

export const LLM_PRESETS: LlmPreset[] = [
  {
    id: "deepseek",
    label: "DeepSeek",
    baseUrl: "https://api.deepseek.com/v1",
    model: "deepseek-chat",
  },
  {
    id: "openai",
    label: "OpenAI",
    baseUrl: "https://api.openai.com/v1",
    model: "gpt-4o-mini",
  },
  {
    id: "siliconflow",
    label: "SiliconFlow",
    baseUrl: "https://api.siliconflow.cn/v1",
    model: "deepseek-ai/DeepSeek-V3",
  },
];

export interface ByokLlmConfig {
  apiKey: string;
  baseUrl: string;
  model: string;
}

const DEFAULT_CONFIG: ByokLlmConfig = {
  apiKey: "",
  baseUrl: LLM_PRESETS[0].baseUrl,
  model: LLM_PRESETS[0].model,
};

function readFromSession(): ByokLlmConfig {
  try {
    const raw = window.sessionStorage.getItem(LLM_CONFIG_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_CONFIG };
    const parsed = JSON.parse(raw) as Partial<ByokLlmConfig>;
    return {
      apiKey: typeof parsed.apiKey === "string" ? parsed.apiKey.trim() : "",
      baseUrl:
        typeof parsed.baseUrl === "string" && parsed.baseUrl.trim()
          ? parsed.baseUrl.trim()
          : DEFAULT_CONFIG.baseUrl,
      model:
        typeof parsed.model === "string" && parsed.model.trim()
          ? parsed.model.trim()
          : DEFAULT_CONFIG.model,
    };
  } catch {
    return { ...DEFAULT_CONFIG };
  }
}

// Reactive state backed by sessionStorage (cleared automatically when tab closes).
export const llmConfigState = reactive<ByokLlmConfig>(readFromSession());

export function getLlmConfig(): ByokLlmConfig {
  return {
    apiKey: llmConfigState.apiKey.trim(),
    baseUrl: llmConfigState.baseUrl.trim() || DEFAULT_CONFIG.baseUrl,
    model: llmConfigState.model.trim() || DEFAULT_CONFIG.model,
  };
}

export function setLlmConfig(next: ByokLlmConfig): void {
  const cleaned: ByokLlmConfig = {
    apiKey: next.apiKey.trim(),
    baseUrl: next.baseUrl.trim() || DEFAULT_CONFIG.baseUrl,
    model: next.model.trim() || DEFAULT_CONFIG.model,
  };
  llmConfigState.apiKey = cleaned.apiKey;
  llmConfigState.baseUrl = cleaned.baseUrl;
  llmConfigState.model = cleaned.model;
  if (cleaned.apiKey) {
    window.sessionStorage.setItem(LLM_CONFIG_STORAGE_KEY, JSON.stringify(cleaned));
  } else {
    window.sessionStorage.removeItem(LLM_CONFIG_STORAGE_KEY);
  }
}

export function clearLlmConfig(): void {
  llmConfigState.apiKey = "";
  llmConfigState.baseUrl = DEFAULT_CONFIG.baseUrl;
  llmConfigState.model = DEFAULT_CONFIG.model;
  window.sessionStorage.removeItem(LLM_CONFIG_STORAGE_KEY);
}

export function buildLlmHeaders(): Record<string, string> {
  const cfg = getLlmConfig();
  if (!cfg.apiKey) return {};
  return {
    "X-LLM-API-Key": cfg.apiKey,
    "X-LLM-Base-Url": cfg.baseUrl,
    "X-LLM-Model": cfg.model,
  };
}
