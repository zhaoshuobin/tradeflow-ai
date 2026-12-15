<script setup lang="ts">
import {
  BookMarked,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  Cpu,
  Globe,
  Loader2,
  Play,
  RefreshCw,
  Save,
  Square,
  Workflow,
} from "lucide-vue-next";
import { onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import QuoteEditorCard from "@/components/QuoteEditorCard.vue";
import {
  SAMPLE_INQUIRY_PRESETS,
  useWorkbenchStore,
} from "@/stores/workbench";
import type { ReplyTone } from "@/types/workbench";

const route = useRoute();
const store = useWorkbenchStore();

const traceExpanded = ref<boolean>(true);
const copied = ref<boolean>(false);
const savedNotice = ref<boolean>(false);

const toneOptions: Array<{ value: ReplyTone; label: string }> = [
  { value: "formal", label: "正式商务" },
  { value: "friendly", label: "热情友好" },
  { value: "negotiate", label: "促单议价" },
];

onMounted(() => {
  const qId = route.query.inquiryId;
  if (typeof qId === "string" && qId.trim()) {
    void store.loadInquiryById(qId.trim());
  }
});

watch(
  () => route.query.inquiryId,
  (qId) => {
    if (typeof qId === "string" && qId.trim() && qId !== store.inquiryId) {
      void store.loadInquiryById(qId.trim());
    }
  },
);

async function handleCopyReply(): Promise<void> {
  if (!store.replyDraft) return;
  await navigator.clipboard.writeText(store.replyDraft);
  copied.value = true;
  window.setTimeout(() => {
    copied.value = false;
  }, 1800);
}

async function handleSaveReply(): Promise<void> {
  await store.saveReplyDraft();
  savedNotice.value = true;
  window.setTimeout(() => {
    savedNotice.value = false;
  }, 1800);
}
</script>

<template>
  <section class="p-5 h-full flex flex-col gap-4">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-3">
        <div
          class="w-10 h-10 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center border border-indigo-100"
        >
          <Workflow class="w-5 h-5" />
        </div>
        <div>
          <h1 class="text-xl font-semibold text-slate-900">智能询盘与报价工作台</h1>
          <p class="text-xs text-slate-500">
            大模型理解与多语种写作 · 纯 Python 查库与确定性算价 · RAG 页码溯源
          </p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <span class="text-xs text-slate-500">一键填入示例：</span>
        <button
          v-for="preset in SAMPLE_INQUIRY_PRESETS"
          :key="preset.id"
          type="button"
          class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:border-indigo-400 hover:text-indigo-700 transition-colors"
          :disabled="store.analyzing"
          @click="store.applyPreset(preset.id)"
        >
          <span class="rounded bg-indigo-50 px-1 py-0.5 font-mono text-[10px] font-semibold text-indigo-600">
            {{ preset.langBadge }}
          </span>
          {{ preset.label }}
        </button>
      </div>
    </header>

    <div
      v-if="store.error"
      class="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2.5 text-sm text-rose-700"
    >
      {{ store.error }}
    </div>

    <div class="grid grid-cols-1 xl:grid-cols-12 gap-4 flex-1 min-h-0">
      <!-- LEFT COLUMN: Email Input + Translation + Intent Tags -->
      <div class="xl:col-span-4 flex flex-col gap-4 min-h-0">
        <div class="rounded-xl bg-white border border-slate-200 shadow-2xs p-4 flex flex-col gap-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-slate-900">原始外语询盘</h2>
            <span
              v-if="store.detectedLang"
              class="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700"
            >
              <Globe class="w-3.5 h-3.5" />
              {{ store.detectedLang }}
            </span>
          </div>

          <textarea
            v-model="store.rawEmail"
            rows="9"
            placeholder="请粘贴客户发来的英语 / 西班牙语 / 德语 / 阿拉伯语询盘邮件，或点击右上角示例一键填入..."
            class="w-full rounded-lg border border-slate-300 p-3 text-xs leading-relaxed font-sans focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 resize-y"
          />

          <div class="flex items-center justify-between gap-2">
            <select
              v-model="store.tone"
              class="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
            >
              <option v-for="opt in toneOptions" :key="opt.value" :value="opt.value">
                语气：{{ opt.label }}
              </option>
            </select>

            <div class="flex items-center gap-2">
              <button
                v-if="store.analyzing"
                type="button"
                class="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-rose-700"
                @click="store.cancelAnalysis()"
              >
                <Square class="w-3.5 h-3.5" />
                停止生成
              </button>
              <button
                v-else
                type="button"
                class="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                :disabled="!store.rawEmail.trim()"
                @click="store.startAnalysis(false)"
              >
                <Play class="w-3.5 h-3.5" />
                AI 解析并算价
              </button>
            </div>
          </div>
        </div>

        <div
          v-if="store.translatedZh || store.parsedIntent"
          class="rounded-xl bg-white border border-slate-200 shadow-2xs p-4 space-y-3"
        >
          <h3 class="text-sm font-semibold text-slate-900">中文翻译与意图提取</h3>
          <p
            v-if="store.translatedZh"
            class="text-xs text-slate-700 leading-relaxed whitespace-pre-wrap bg-slate-50 rounded-lg p-3 border border-slate-200"
          >
            {{ store.translatedZh }}
          </p>

          <div v-if="store.parsedIntent" class="flex flex-wrap gap-1.5 text-xs">
            <span
              v-if="store.parsedIntent.incoterm"
              class="rounded-md bg-emerald-50 border border-emerald-200 px-2 py-0.5 font-medium text-emerald-700"
            >
              条款: {{ store.parsedIntent.incoterm }}
            </span>
            <span
              v-if="store.parsedIntent.destination_port"
              class="rounded-md bg-sky-50 border border-sky-200 px-2 py-0.5 font-medium text-sky-700"
            >
              港口: {{ store.parsedIntent.destination_port }}
            </span>
            <span
              v-for="(item, idx) in store.parsedIntent.items ?? []"
              :key="idx"
              class="rounded-md bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-indigo-700"
            >
              {{ item.query }} × {{ item.qty }}
            </span>
          </div>

          <div
            v-if="store.parsedIntent?.questions && store.parsedIntent.questions.length > 0"
            class="text-xs text-slate-600 space-y-1"
          >
            <div class="font-medium text-slate-700">客户关注点：</div>
            <ul class="list-disc pl-4 space-y-0.5">
              <li v-for="(q, idx) in store.parsedIntent.questions" :key="idx">
                {{ q }}
              </li>
            </ul>
          </div>
        </div>
      </div>

      <!-- MIDDLE COLUMN: Agent Tool Trace Timeline + Editable Quote Table -->
      <div class="xl:col-span-4 flex flex-col gap-4 min-h-0">
        <div class="rounded-xl bg-white border border-slate-200 shadow-2xs overflow-hidden">
          <button
            type="button"
            class="w-full px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between text-left"
            @click="traceExpanded = !traceExpanded"
          >
            <div class="flex items-center gap-2">
              <Cpu class="w-4 h-4 text-indigo-600" />
              <span class="text-sm font-semibold text-slate-900">Agent 工具调用轨迹</span>
              <span class="rounded-full bg-slate-200 px-2 py-0.5 text-[11px] font-mono text-slate-700">
                {{ store.toolSteps.length }} 步
              </span>
            </div>
            <ChevronDown v-if="traceExpanded" class="w-4 h-4 text-slate-500" />
            <ChevronRight v-else class="w-4 h-4 text-slate-500" />
          </button>

          <div v-if="traceExpanded" class="p-4 space-y-2.5 max-h-64 overflow-y-auto">
            <div
              v-if="store.toolSteps.length === 0"
              class="text-xs text-slate-400 text-center py-6"
            >
              {{ store.analyzing ? "Agent 正在解析客户意图..." : "点击左侧“AI 解析并算价”查看实时工具调用轨迹" }}
            </div>

            <div
              v-for="step in store.toolSteps"
              :key="step.step"
              class="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 text-xs space-y-1"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="font-mono font-semibold text-indigo-700">
                  #{{ step.step }} {{ step.tool }}
                </span>
                <Loader2
                  v-if="step.status === 'running'"
                  class="w-3.5 h-3.5 text-indigo-500 animate-spin"
                />
                <CheckCircle2 v-else class="w-3.5 h-3.5 text-emerald-600" />
              </div>
              <div
                v-if="Object.keys(step.args).length > 0"
                class="font-mono text-[11px] text-slate-500 truncate"
                :title="JSON.stringify(step.args)"
              >
                args: {{ JSON.stringify(step.args) }}
              </div>
              <div v-if="step.summary" class="text-slate-700 font-medium">
                → {{ step.summary }}
              </div>
            </div>
          </div>
        </div>

        <QuoteEditorCard
          v-if="store.quoteDraft"
          :quote="store.quoteDraft"
          :saving="store.savingQuote"
          @recalculate="store.recalculateQuote"
        />

        <div
          v-else
          class="rounded-xl bg-white border border-dashed border-slate-300 p-8 text-center text-xs text-slate-400"
        >
          报价单将在 Agent 调用 `calculate_quote` 后实时生成，支持行内编辑单价/数量/附加费并由后端确定性重算。
        </div>
      </div>

      <!-- RIGHT COLUMN: Streaming Reply Editor + Citations -->
      <div class="xl:col-span-4 flex flex-col gap-4 min-h-0">
        <div class="rounded-xl bg-white border border-slate-200 shadow-2xs p-4 flex flex-col gap-3 flex-1">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-sm font-semibold text-slate-900">外语商务回复草稿</h2>

            <div class="flex items-center gap-1.5">
              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                :disabled="store.analyzing || !store.rawEmail.trim()"
                title="按当前语气重新生成"
                @click="store.startAnalysis(true)"
              >
                <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': store.analyzing }" />
                重写
              </button>
              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                :disabled="!store.inquiryId || store.savingReply"
                @click="handleSaveReply"
              >
                <Check v-if="savedNotice" class="w-3.5 h-3.5 text-emerald-600" />
                <Save v-else class="w-3.5 h-3.5" />
                {{ savedNotice ? "已保存" : "保存" }}
              </button>
              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                :disabled="!store.replyDraft"
                @click="handleCopyReply"
              >
                <Check v-if="copied" class="w-3.5 h-3.5" />
                <Copy v-else class="w-3.5 h-3.5" />
                {{ copied ? "已复制" : "复制" }}
              </button>
            </div>
          </div>

          <textarea
            v-model="store.replyDraft"
            rows="14"
            placeholder="AI 将严格引用中间栏的确定性报价金额与知识库片段，在此流式生成对应语种的商务邮件..."
            class="w-full flex-1 rounded-lg border border-slate-300 p-3 text-xs leading-relaxed focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 resize-y"
          />

          <div
            v-if="store.tokenUsage"
            class="flex items-center justify-between text-[11px] text-slate-500 font-mono pt-1 border-t border-slate-100"
          >
            <span>
              Tokens: {{ store.tokenUsage.prompt_tokens }} in /
              {{ store.tokenUsage.completion_tokens }} out
            </span>
            <span>耗时: {{ (store.tokenUsage.latency_ms / 1000).toFixed(2) }}s</span>
          </div>
        </div>

        <div class="rounded-xl bg-white border border-slate-200 shadow-2xs p-4 space-y-2.5">
          <div class="flex items-center gap-2">
            <BookMarked class="w-4 h-4 text-sky-600" />
            <h3 class="text-sm font-semibold text-slate-900">
              知识库引用溯源（{{ store.citations.length }}）
            </h3>
          </div>

          <div v-if="store.citations.length === 0" class="text-xs text-slate-400">
            本次回复未命中企业知识库文档；可在「企业知识库」上传 PDF / Markdown 后自动触发引用溯源。
          </div>

          <div v-else class="space-y-2 max-h-48 overflow-y-auto">
            <article
              v-for="(cite, idx) in store.citations"
              :key="idx"
              class="rounded-lg bg-sky-50/70 border border-sky-200 p-2.5 text-xs space-y-1"
            >
              <div class="font-medium text-sky-900">
                {{ cite.doc_name }} · 第 {{ cite.page_number }} 页
              </div>
              <p class="text-slate-700 leading-relaxed">{{ cite.snippet }}</p>
            </article>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
