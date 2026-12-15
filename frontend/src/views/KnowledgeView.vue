<script setup lang="ts">
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
} from "lucide-vue-next";
import { onMounted, onUnmounted, ref } from "vue";

import { useKnowledgeStore } from "@/stores/knowledge";
import type { KnowledgeDocument } from "@/types/knowledge";

const store = useKnowledgeStore();

const isDragging = ref<boolean>(false);
const queryInput = ref<string>("");

onMounted(() => {
  void store.fetchDocuments();
});

onUnmounted(() => {
  store.stopPolling();
});

async function handleSelectedFiles(files: FileList | null): Promise<void> {
  if (!files || files.length === 0) return;
  for (const file of Array.from(files)) {
    try {
      await store.uploadDocument(file);
    } catch {
      // Error already surfaced in store.error
    }
  }
}

function handleFileInputChange(event: Event): void {
  const target = event.target as HTMLInputElement;
  void handleSelectedFiles(target.files);
  target.value = "";
}

function handleDrop(event: DragEvent): void {
  isDragging.value = false;
  void handleSelectedFiles(event.dataTransfer?.files ?? null);
}

async function handleDelete(doc: KnowledgeDocument): Promise<void> {
  const confirmed = window.confirm(
    `确认删除文档「${doc.filename}」及其全部 ${doc.chunk_count} 个检索切片？`,
  );
  if (!confirmed) return;
  await store.removeDocument(doc.id);
}

function handleSearchSubmit(): void {
  void store.runHybridSearch(queryInput.value, 5);
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString();
}
</script>

<template>
  <section class="p-6 space-y-6 max-w-7xl mx-auto">
    <header class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <div
          class="w-10 h-10 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center border border-sky-100"
        >
          <BookOpen class="w-5 h-5" />
        </div>
        <div>
          <h1 class="text-xl font-semibold text-slate-900">企业 RAG 知识库</h1>
          <p class="text-sm text-slate-500">
            上传产品手册、认证文件或出口 FAQ（PDF / Markdown），按页滑窗切片并支持 pgvector + 关键词 RRF 混合检索
          </p>
        </div>
      </div>

      <button
        type="button"
        class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        :disabled="store.loading"
        @click="store.fetchDocuments()"
      >
        <RefreshCw class="w-4 h-4 text-slate-500" :class="{ 'animate-spin': store.loading }" />
        刷新状态
      </button>
    </header>

    <div
      class="rounded-xl border-2 border-dashed p-8 text-center transition-colors"
      :class="
        isDragging
          ? 'border-indigo-500 bg-indigo-50/50'
          : 'border-slate-300 bg-white hover:border-indigo-400'
      "
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="isDragging = false"
      @drop.prevent="handleDrop"
    >
      <UploadCloud class="w-9 h-9 mx-auto text-indigo-500 mb-2.5" />
      <p class="text-sm font-medium text-slate-800">
        拖拽 PDF / Markdown 文档到此处，或点击选择文件上传
      </p>
      <p class="text-xs text-slate-500 mt-1">
        支持 `.pdf`、`.md`、`.markdown`；系统将自动按页提取、滑窗切片（500 字 / 重叠 80 字）并异步生成向量
      </p>
      <label
        class="mt-4 inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 cursor-pointer"
      >
        <Loader2 v-if="store.uploading" class="w-4 h-4 animate-spin" />
        <span>{{ store.uploading ? "正在上传..." : "选择知识库文档" }}</span>
        <input
          type="file"
          accept=".pdf,.md,.markdown"
          multiple
          class="hidden"
          :disabled="store.uploading"
          @change="handleFileInputChange"
        />
      </label>
    </div>

    <div
      v-if="store.error"
      class="rounded-lg bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700"
    >
      {{ store.error }}
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div class="lg:col-span-2 rounded-xl bg-white border border-slate-200 shadow-2xs overflow-hidden">
        <div class="px-4 py-3 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
          <h2 class="text-sm font-semibold text-slate-800">
            已入库文档（{{ store.total }}）
          </h2>
          <span class="text-xs text-slate-500">解析中文档将自动轮询状态</span>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b border-slate-200 text-xs font-medium text-slate-500 uppercase">
                <th class="px-4 py-2.5">文档名称</th>
                <th class="px-4 py-2.5">解析状态</th>
                <th class="px-4 py-2.5">切片数</th>
                <th class="px-4 py-2.5">上传时间</th>
                <th class="px-4 py-2.5 text-right">操作</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-200 text-sm">
              <tr v-if="store.loading && store.documents.length === 0">
                <td colspan="5" class="px-4 py-10 text-center text-slate-400">
                  正在加载知识库文档...
                </td>
              </tr>
              <tr v-else-if="store.documents.length === 0">
                <td colspan="5" class="px-4 py-10 text-center text-slate-400">
                  暂未上传知识库文档，上传产品规格书或外贸 FAQ 后即可被 Agent 引用溯源。
                </td>
              </tr>

              <tr
                v-for="doc in store.documents"
                :key="doc.id"
                class="hover:bg-slate-50/70"
              >
                <td class="px-4 py-3">
                  <div class="flex items-center gap-2">
                    <FileText class="w-4 h-4 text-slate-400 shrink-0" />
                    <div class="min-w-0">
                      <div class="font-medium text-slate-900 truncate max-w-xs">
                        {{ doc.filename }}
                      </div>
                      <span
                        class="inline-block mt-0.5 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-mono uppercase text-slate-600"
                      >
                        {{ doc.file_type }}
                      </span>
                    </div>
                  </div>
                  <div
                    v-if="doc.status === 'failed' && doc.error_msg"
                    class="mt-1 text-xs text-rose-600"
                  >
                    {{ doc.error_msg }}
                  </div>
                </td>

                <td class="px-4 py-3 whitespace-nowrap">
                  <span
                    v-if="doc.status === 'ready'"
                    class="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700"
                  >
                    <CheckCircle2 class="w-3.5 h-3.5" />
                    已就绪
                  </span>
                  <span
                    v-else-if="doc.status === 'processing'"
                    class="inline-flex items-center gap-1 rounded-full bg-sky-50 px-2.5 py-0.5 text-xs font-medium text-sky-700"
                  >
                    <Loader2 class="w-3.5 h-3.5 animate-spin" />
                    解析切片中
                  </span>
                  <span
                    v-else-if="doc.status === 'pending'"
                    class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700"
                  >
                    <Clock class="w-3.5 h-3.5" />
                    排队中
                  </span>
                  <span
                    v-else
                    class="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700"
                  >
                    <AlertCircle class="w-3.5 h-3.5" />
                    解析失败
                  </span>
                </td>

                <td class="px-4 py-3 font-mono text-xs text-slate-700">
                  {{ doc.chunk_count }}
                </td>

                <td class="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                  {{ formatDate(doc.created_at) }}
                </td>

                <td class="px-4 py-3 text-right">
                  <button
                    type="button"
                    class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                    title="删除文档及切片"
                    @click="handleDelete(doc)"
                  >
                    <Trash2 class="w-4 h-4" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="rounded-xl bg-white border border-slate-200 shadow-2xs flex flex-col">
        <div class="px-4 py-3 border-b border-slate-200 bg-slate-50">
          <h2 class="text-sm font-semibold text-slate-800">RRF 混合检索调试</h2>
          <p class="text-xs text-slate-500 mt-0.5">
            验证 pgvector 向量 + 关键词融合召回与页码溯源
          </p>
        </div>

        <form class="p-4 border-b border-slate-200 flex gap-2" @submit.prevent="handleSearchSubmit">
          <div class="relative flex-1">
            <Search
              class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            />
            <input
              v-model="queryInput"
              type="text"
              placeholder="如：CE RoHS 认证 / UN38.3 / 交期..."
              class="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <button
            type="submit"
            :disabled="store.searching || !queryInput.trim()"
            class="rounded-lg bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {{ store.searching ? "检索中" : "检索" }}
          </button>
        </form>

        <div class="p-4 space-y-3 flex-1 overflow-y-auto max-h-[420px]">
          <div
            v-if="store.searchError"
            class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700"
          >
            {{ store.searchError }}
          </div>

          <div
            v-else-if="!store.lastQuery"
            class="text-xs text-slate-400 text-center py-8"
          >
            输入外贸关键词测试混合检索效果
          </div>

          <div
            v-else-if="store.searchHits.length === 0 && !store.searching"
            class="text-xs text-slate-400 text-center py-8"
          >
            未检索到匹配片段，请先上传文档或更换关键词。
          </div>

          <article
            v-for="hit in store.searchHits"
            :key="hit.chunk_id"
            class="rounded-lg border border-slate-200 bg-slate-50/70 p-3 space-y-1.5"
          >
            <div class="flex items-center justify-between gap-2 text-xs">
              <span class="font-medium text-indigo-700 truncate">
                {{ hit.doc_name }} · 第 {{ hit.page_number }} 页
              </span>
              <span class="font-mono text-[11px] text-slate-500 shrink-0">
                RRF {{ hit.rrf_score.toFixed(4) }}
              </span>
            </div>
            <p class="text-xs text-slate-700 leading-relaxed">
              {{ hit.snippet }}
            </p>
            <div class="flex items-center gap-2 text-[11px] text-slate-400 font-mono">
              <span>Vector: {{ hit.vector_rank ? `#${hit.vector_rank}` : "-" }}</span>
              <span>Keyword: {{ hit.keyword_rank ? `#${hit.keyword_rank}` : "-" }}</span>
              <span
                v-if="hit.rerank_score !== null"
                class="text-emerald-600 font-semibold"
              >
                Rerank: {{ hit.rerank_score.toFixed(4) }}
              </span>
            </div>
          </article>
        </div>
      </div>
    </div>
  </section>
</template>
