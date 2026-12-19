<script setup lang="ts">
import { ref, watch } from "vue";
import { Eye, EyeOff, KeyRound, ShieldCheck, Trash2, X } from "lucide-vue-next";

import {
  LLM_PRESETS,
  clearLlmConfig,
  getLlmConfig,
  setLlmConfig,
  type LlmPreset,
} from "@/api/llmConfig";

const props = defineProps<{
  open: boolean;
}>();

const emit = defineEmits<{
  close: [];
}>();

const apiKey = ref("");
const baseUrl = ref(LLM_PRESETS[0].baseUrl);
const model = ref(LLM_PRESETS[0].model);
const showKey = ref(false);
const errorMsg = ref("");

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      const current = getLlmConfig();
      apiKey.value = current.apiKey;
      baseUrl.value = current.baseUrl;
      model.value = current.model;
      showKey.value = false;
      errorMsg.value = "";
    }
  },
  { immediate: true },
);

function applyPreset(preset: LlmPreset): void {
  baseUrl.value = preset.baseUrl;
  model.value = preset.model;
  errorMsg.value = "";
}

function handleSave(): void {
  const cleanedUrl = baseUrl.value.trim();
  if (apiKey.value.trim() && !cleanedUrl.startsWith("https://")) {
    errorMsg.value = "Base URL 必须使用 https:// 协议（支持 DeepSeek / OpenAI / SiliconFlow / DashScope）。";
    return;
  }
  setLlmConfig({
    apiKey: apiKey.value,
    baseUrl: cleanedUrl,
    model: model.value,
  });
  emit("close");
}

function handleClear(): void {
  clearLlmConfig();
  apiKey.value = "";
  baseUrl.value = LLM_PRESETS[0].baseUrl;
  model.value = LLM_PRESETS[0].model;
  errorMsg.value = "";
  emit("close");
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 backdrop-blur-xs p-4"
      @click.self="emit('close')"
    >
      <div class="w-full max-w-md rounded-xl bg-white shadow-2xl border border-slate-200 overflow-hidden">
        <div class="flex items-center justify-between px-5 py-4 border-b border-slate-200 bg-slate-50">
          <div class="flex items-center gap-2 text-slate-900">
            <KeyRound class="w-5 h-5 text-indigo-600" />
            <h2 class="text-base font-semibold">模型 API Key 设置（BYOK）</h2>
          </div>
          <button
            type="button"
            class="p-1 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"
            @click="emit('close')"
          >
            <X class="w-4 h-4" />
          </button>
        </div>

        <form class="p-5 space-y-4" @submit.prevent="handleSave">
          <div class="rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2.5 flex items-start gap-2 text-xs text-emerald-800 leading-relaxed">
            <ShieldCheck class="w-4 h-4 shrink-0 mt-0.5 text-emerald-600" />
            <div>
              <strong>临时安全存储：</strong>Key 仅保存在当前浏览器标签页的
              <code class="font-mono bg-emerald-100 px-1 rounded">sessionStorage</code>
              中（关闭标签页自动清除），每次分析随请求头发送给后端调用一次，<strong>后端不落盘、不存库、不记日志</strong>。
            </div>
          </div>

          <div>
            <div class="text-xs font-medium text-slate-600 mb-1.5">快捷预设</div>
            <div class="flex flex-wrap gap-2">
              <button
                v-for="preset in LLM_PRESETS"
                :key="preset.id"
                type="button"
                class="px-3 py-1 text-xs rounded-full border transition-colors"
                :class="
                  baseUrl.trim() === preset.baseUrl
                    ? 'border-indigo-500 bg-indigo-50 text-indigo-700 font-medium'
                    : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                "
                @click="applyPreset(preset)"
              >
                {{ preset.label }}
              </button>
            </div>
          </div>

          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              API Key（留空则使用后端默认或演示模式）
            </label>
            <div class="relative">
              <input
                v-model="apiKey"
                :type="showKey ? 'text' : 'password'"
                autocomplete="off"
                placeholder="sk-..."
                class="w-full rounded-lg border border-slate-300 px-3 py-2 pr-9 text-sm font-mono text-slate-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 outline-none"
              />
              <button
                type="button"
                class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                :title="showKey ? '隐藏 Key' : '显示 Key'"
                @click="showKey = !showKey"
              >
                <EyeOff v-if="showKey" class="w-4 h-4" />
                <Eye v-else class="w-4 h-4" />
              </button>
            </div>
          </div>

          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              Base URL（HTTPS 白名单）
            </label>
            <input
              v-model="baseUrl"
              type="text"
              placeholder="https://api.deepseek.com/v1"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono text-slate-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 outline-none"
            />
          </div>

          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              模型名称
            </label>
            <input
              v-model="model"
              type="text"
              placeholder="deepseek-chat"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono text-slate-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 outline-none"
            />
          </div>

          <p v-if="errorMsg" class="text-xs text-rose-600">{{ errorMsg }}</p>

          <div class="flex items-center justify-between pt-2 border-t border-slate-100">
            <button
              type="button"
              class="inline-flex items-center gap-1.5 text-xs text-rose-600 hover:text-rose-700 px-2 py-1.5 rounded-md hover:bg-rose-50 transition-colors"
              @click="handleClear"
            >
              <Trash2 class="w-3.5 h-3.5" />
              清除并切回演示模式
            </button>
            <div class="flex items-center gap-2">
              <button
                type="button"
                class="px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                @click="emit('close')"
              >
                取消
              </button>
              <button
                type="submit"
                class="px-4 py-2 text-xs font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg shadow-sm transition-colors"
              >
                保存并启用
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  </Teleport>
</template>
