<script setup lang="ts">
import {
  BookMarked,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  Globe,
  Loader2,
  Play,
  RefreshCw,
  Save,
  Square,
  Terminal,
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
  <section class="h-full flex flex-col">
    <!-- Crisp Top Bar -->
    <header
      class="bg-white border-b border-slate-200 px-5 py-3 flex flex-wrap items-center justify-between gap-3"
    >
      <div class="flex items-center gap-3">
        <h1 class="text-base font-semibold text-slate-900 tracking-tight">
          询盘与报价工作台
        </h1>
        <span class="text-slate-300">|</span>
        <span class="text-xs text-slate-500">RFQ 邮件解析 · 阶梯算价 · 商务回函</span>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <span class="text-xs text-slate-400 mr-1">待处理询盘</span>
        <button
          v-for="preset in SAMPLE_INQUIRY_PRESETS"
          :key="preset.id"
          type="button"
          class="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-white hover:border-slate-400 hover:text-slate-900 transition-colors"
          :disabled="store.analyzing"
          @click="store.applyPreset(preset.id)"
        >
          <span class="font-mono text-[10px] font-semibold text-slate-500">
            {{ preset.langBadge }}
          </span>
          {{ preset.label }}
        </button>
      </div>
    </header>

    <div class="p-5 flex-1 flex flex-col gap-4 min-h-0">
      <div
        v-if="store.error"
        class="rounded-md bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs text-rose-700"
      >
        {{ store.error }}
      </div>

      <div class="grid grid-cols-1 xl:grid-cols-12 gap-4 flex-1 min-h-0">
        <!-- LEFT COLUMN: Email Input + Translation + Intent Tags -->
        <div class="xl:col-span-4 flex flex-col gap-4 min-h-0">
          <div class="rounded-lg bg-white border border-slate-200 p-4 flex flex-col gap-3">
            <div class="flex items-center justify-between">
              <h2 class="text-xs font-semibold uppercase tracking-wider text-slate-500">
                客户原始询盘
              </h2>
              <span
                v-if="store.detectedLang"
                class="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-700"
              >
                <Globe class="w-3 h-3 text-slate-500" />
                {{ store.detectedLang }}
              </span>
            </div>

            <textarea
              v-model="store.rawEmail"
              rows="9"
              placeholder="粘贴客户发来的外语询盘邮件，或从右上角选择待处理询盘..."
              class="w-full rounded-md border border-slate-200 bg-slate-50/40 p-3 text-xs leading-relaxed font-sans text-slate-800 focus:bg-white focus:border-slate-900 focus:outline-none resize-y"
            />

            <div class="flex items-center justify-between gap-2">
              <select
                v-model="store.tone"
                class="rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-slate-900 focus:outline-none"
              >
                <option v-for="opt in toneOptions" :key="opt.value" :value="opt.value">
                  回函语气：{{ opt.label }}
                </option>
              </select>

              <div class="flex items-center gap-2">
                <button
                  v-if="store.analyzing"
                  type="button"
                  class="inline-flex items-center gap-1.5 rounded-md bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700"
                  @click="store.cancelAnalysis()"
                >
                  <Square class="w-3 h-3" />
                  停止
                </button>
                <button
                  v-else
                  type="button"
                  class="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-40 transition-colors"
                  :disabled="!store.rawEmail.trim()"
                  @click="store.startAnalysis(false)"
                >
                  <Play class="w-3 h-3" />
                  解析并核算报价
                </button>
              </div>
            </div>
          </div>

          <div
            v-if="store.translatedZh || store.parsedIntent"
            class="rounded-lg bg-white border border-slate-200 p-4 space-y-3"
          >
            <h3 class="text-xs font-semibold uppercase tracking-wider text-slate-500">
              中文译文与结构化需求
            </h3>
            <p
              v-if="store.translatedZh"
              class="text-xs text-slate-700 leading-relaxed whitespace-pre-wrap bg-slate-50 rounded-md p-3 border border-slate-200/80"
            >
              {{ store.translatedZh }}
            </p>

            <div v-if="store.parsedIntent" class="flex flex-wrap gap-1.5 text-xs">
              <span
                v-if="store.parsedIntent.incoterm"
                class="rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 font-medium text-emerald-800"
              >
                条款: {{ store.parsedIntent.incoterm }}
              </span>
              <span
                v-if="store.parsedIntent.destination_port"
                class="rounded bg-blue-50 border border-blue-200 px-2 py-0.5 font-medium text-blue-800"
              >
                港口: {{ store.parsedIntent.destination_port }}
              </span>
              <span
                v-for="(item, idx) in store.parsedIntent.items ?? []"
                :key="idx"
                class="rounded bg-slate-100 border border-slate-200 px-2 py-0.5 text-slate-800 font-medium"
              >
                {{ item.query }} × {{ item.qty }}
              </span>
            </div>

            <div
              v-if="store.parsedIntent?.questions && store.parsedIntent.questions.length > 0"
              class="text-xs text-slate-600 space-y-1"
            >
              <div class="font-medium text-slate-700">客户关注项：</div>
              <ul class="list-disc pl-4 space-y-0.5">
                <li v-for="(q, idx) in store.parsedIntent.questions" :key="idx">
                  {{ q }}
                </li>
              </ul>
            </div>
          </div>
        </div>

        <!-- MIDDLE COLUMN: Execution Trace + Editable Quote Table -->
        <div class="xl:col-span-4 flex flex-col gap-4 min-h-0">
          <div class="rounded-lg bg-white border border-slate-200 overflow-hidden">
            <button
              type="button"
              class="w-full px-4 py-2.5 bg-slate-50/80 border-b border-slate-200 flex items-center justify-between text-left"
              @click="traceExpanded = !traceExpanded"
            >
              <div class="flex items-center gap-2">
                <Terminal class="w-3.5 h-3.5 text-slate-600" />
                <span class="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  执行链路
                </span>
                <span class="rounded bg-slate-200/80 px-1.5 py-0.5 text-[11px] font-mono text-slate-700">
                  {{ store.toolSteps.length }} 步
                </span>
              </div>
              <ChevronDown v-if="traceExpanded" class="w-4 h-4 text-slate-400" />
              <ChevronRight v-else class="w-4 h-4 text-slate-400" />
            </button>

            <div v-if="traceExpanded" class="p-3.5 space-y-2 max-h-60 overflow-y-auto">
              <div
                v-if="store.toolSteps.length === 0"
                class="text-xs text-slate-400 text-center py-5"
              >
                {{ store.analyzing ? "正在解析邮件并匹配产品与政策..." : "等待解析询盘邮件" }}
              </div>

              <div
                v-for="step in store.toolSteps"
                :key="step.step"
                class="rounded-md border border-slate-200 bg-slate-50/50 p-2.5 text-xs space-y-1"
              >
                <div class="flex items-center justify-between gap-2">
                  <span class="font-mono font-semibold text-slate-800">
                    #{{ step.step }} {{ step.tool }}
                  </span>
                  <Loader2
                    v-if="step.status === 'running'"
                    class="w-3.5 h-3.5 text-slate-600 animate-spin"
                  />
                  <CheckCircle2 v-else class="w-3.5 h-3.5 text-emerald-600" />
                </div>
                <div
                  v-if="Object.keys(step.args).length > 0"
                  class="font-mono text-[11px] text-slate-500 truncate"
                  :title="JSON.stringify(step.args)"
                >
                  {{ JSON.stringify(step.args) }}
                </div>
                <div v-if="step.summary" class="text-slate-700">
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
            class="rounded-lg bg-white border border-dashed border-slate-300 p-8 text-center text-xs text-slate-400"
          >
            解析完成后自动生成报价单，支持行内调整单价、数量、附加费并导出 PDF。
          </div>
        </div>

        <!-- RIGHT COLUMN: Streaming Reply Editor + Citations -->
        <div class="xl:col-span-4 flex flex-col gap-4 min-h-0">
          <div class="rounded-lg bg-white border border-slate-200 p-4 flex flex-col gap-3 flex-1">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h2 class="text-xs font-semibold uppercase tracking-wider text-slate-500">
                商务回复草稿
              </h2>

              <div class="flex items-center gap-1.5">
                <button
                  type="button"
                  class="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                  :disabled="store.analyzing || !store.rawEmail.trim()"
                  title="按当前语气重新生成"
                  @click="store.startAnalysis(true)"
                >
                  <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': store.analyzing }" />
                  重写
                </button>
                <button
                  type="button"
                  class="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                  :disabled="!store.inquiryId || store.savingReply"
                  @click="handleSaveReply"
                >
                  <Check v-if="savedNotice" class="w-3 h-3 text-emerald-600" />
                  <Save v-else class="w-3 h-3" />
                  {{ savedNotice ? "已保存" : "保存" }}
                </button>
                <button
                  type="button"
                  class="inline-flex items-center gap-1 rounded-md bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-40"
                  :disabled="!store.replyDraft"
                  @click="handleCopyReply"
                >
                  <Check v-if="copied" class="w-3 h-3" />
                  <Copy v-else class="w-3 h-3" />
                  {{ copied ? "已复制" : "复制" }}
                </button>
              </div>
            </div>

            <textarea
              v-model="store.replyDraft"
              rows="14"
              placeholder="解析报价后将在此生成对应语种的商务回复邮件草稿，支持人工编辑与保存..."
              class="w-full flex-1 rounded-md border border-slate-200 bg-slate-50/40 p-3 text-xs leading-relaxed text-slate-800 focus:bg-white focus:border-slate-900 focus:outline-none resize-y"
            />

            <div
              v-if="store.tokenUsage"
              class="flex items-center justify-between text-[11px] text-slate-400 font-mono pt-1.5 border-t border-slate-100"
            >
              <span>
                Tokens: {{ store.tokenUsage.prompt_tokens }} in /
                {{ store.tokenUsage.completion_tokens }} out
              </span>
              <span>{{ (store.tokenUsage.latency_ms / 1000).toFixed(2) }}s</span>
            </div>
          </div>

          <div class="rounded-lg bg-white border border-slate-200 p-4 space-y-2.5">
            <div class="flex items-center gap-2">
              <BookMarked class="w-3.5 h-3.5 text-slate-500" />
              <h3 class="text-xs font-semibold uppercase tracking-wider text-slate-500">
                条款溯源（{{ store.citations.length }}）
              </h3>
            </div>

            <div v-if="store.citations.length === 0" class="text-xs text-slate-400">
              当前回复未引用政策文档。
            </div>

            <div v-else class="space-y-2 max-h-48 overflow-y-auto">
              <article
                v-for="(cite, idx) in store.citations"
                :key="idx"
                class="rounded-md bg-slate-50 border border-slate-200 p-2.5 text-xs space-y-1"
              >
                <div class="font-medium text-slate-900">
                  {{ cite.doc_name }} · 第 {{ cite.page_number }} 页
                </div>
                <p class="text-slate-600 leading-relaxed">{{ cite.snippet }}</p>
              </article>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
