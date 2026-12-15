<script setup lang="ts">
import {
  Activity,
  ArrowUpRight,
  Clock,
  Coins,
  DollarSign,
  Globe,
  KanbanSquare,
  RefreshCw,
} from "lucide-vue-next";
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { fetchDashboardStats } from "@/api/dashboard";
import * as inquiriesApi from "@/api/inquiries";
import type { DashboardStats } from "@/types/dashboard";
import type { InquiryRecord, InquiryStatus } from "@/types/workbench";

interface KanbanColumn {
  status: InquiryStatus;
  title: string;
  accentClass: string;
  badgeClass: string;
}

const columns: KanbanColumn[] = [
  {
    status: "pending",
    title: "待报价",
    accentClass: "border-t-amber-400",
    badgeClass: "bg-amber-50 text-amber-700",
  },
  {
    status: "quoted",
    title: "已报价",
    accentClass: "border-t-indigo-500",
    badgeClass: "bg-indigo-50 text-indigo-700",
  },
  {
    status: "following",
    title: "跟进中",
    accentClass: "border-t-sky-500",
    badgeClass: "bg-sky-50 text-sky-700",
  },
  {
    status: "won",
    title: "已成单",
    accentClass: "border-t-emerald-500",
    badgeClass: "bg-emerald-50 text-emerald-700",
  },
];

const router = useRouter();
const inquiries = ref<InquiryRecord[]>([]);
const stats = ref<DashboardStats | null>(null);
const loading = ref<boolean>(false);
const error = ref<string | null>(null);
const draggingId = ref<string | null>(null);

const groupedInquiries = computed<Record<InquiryStatus, InquiryRecord[]>>(() => {
  const map: Record<InquiryStatus, InquiryRecord[]> = {
    pending: [],
    quoted: [],
    following: [],
    won: [],
    lost: [],
  };
  for (const item of inquiries.value) {
    if (map[item.status]) {
      map[item.status].push(item);
    } else {
      map.pending.push(item);
    }
  }
  return map;
});

async function loadData(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const [listResp, statsResp] = await Promise.all([
      inquiriesApi.listInquiries({ limit: 100 }),
      fetchDashboardStats(),
    ]);
    inquiries.value = listResp.items;
    stats.value = statsResp;
  } catch (err: unknown) {
    error.value = err instanceof Error ? err.message : "加载看板数据失败";
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void loadData();
});

async function moveInquiryStatus(
  inquiryId: string,
  newStatus: InquiryStatus,
): Promise<void> {
  const target = inquiries.value.find((i) => i.id === inquiryId);
  if (!target || target.status === newStatus) return;

  const previousStatus = target.status;
  target.status = newStatus;
  try {
    await inquiriesApi.updateInquiry(inquiryId, { status: newStatus });
    stats.value = await fetchDashboardStats();
  } catch (err: unknown) {
    target.status = previousStatus;
    error.value = err instanceof Error ? err.message : "更新询盘状态失败";
  }
}

function handleDragStart(inquiryId: string): void {
  draggingId.value = inquiryId;
}

function handleDrop(columnStatus: InquiryStatus): void {
  if (!draggingId.value) return;
  const id = draggingId.value;
  draggingId.value = null;
  void moveInquiryStatus(id, columnStatus);
}

function handleStatusSelect(inquiryId: string, event: Event): void {
  const target = event.target as HTMLSelectElement;
  void moveInquiryStatus(inquiryId, target.value as InquiryStatus);
}

function openInWorkbench(inquiryId: string): void {
  void router.push({ name: "workbench", query: { inquiryId } });
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString();
}
</script>

<template>
  <section class="p-6 space-y-6 max-w-7xl mx-auto">
    <header class="flex flex-wrap items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <div
          class="w-10 h-10 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center border border-amber-100"
        >
          <KanbanSquare class="w-5 h-5" />
        </div>
        <div>
          <h1 class="text-xl font-semibold text-slate-900">询盘跟进看板与统计</h1>
          <p class="text-sm text-slate-500">
            拖拽卡片或下拉切换跟进状态，点击卡片一键回溯到工作台查看报价与回复草稿
          </p>
        </div>
      </div>

      <button
        type="button"
        class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        :disabled="loading"
        @click="loadData"
      >
        <RefreshCw class="w-4 h-4 text-slate-500" :class="{ 'animate-spin': loading }" />
        刷新看板
      </button>
    </header>

    <!-- T4.2 Lightweight Stats Cards -->
    <div v-if="stats" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="rounded-xl bg-white border border-slate-200 p-4 shadow-2xs">
        <div class="flex items-center justify-between text-xs text-slate-500">
          <span>累计处理询盘</span>
          <Activity class="w-4 h-4 text-indigo-500" />
        </div>
        <div class="mt-2 text-2xl font-bold text-slate-900 font-mono">
          {{ stats.total_inquiries }}
        </div>
        <div class="mt-1 text-[11px] text-slate-500">
          已报价 {{ stats.status_counts.quoted ?? 0 }} · 跟进
          {{ stats.status_counts.following ?? 0 }} · 成单
          {{ stats.status_counts.won ?? 0 }}
        </div>
      </div>

      <div class="rounded-xl bg-white border border-slate-200 p-4 shadow-2xs">
        <div class="flex items-center justify-between text-xs text-slate-500">
          <span>平均 Agent 响应耗时</span>
          <Clock class="w-4 h-4 text-sky-500" />
        </div>
        <div class="mt-2 text-2xl font-bold text-slate-900 font-mono">
          {{ stats.avg_latency_ms > 0 ? `${(stats.avg_latency_ms / 1000).toFixed(2)}s` : "-" }}
        </div>
        <div class="mt-1 text-[11px] text-slate-500">
          包含意图解析、工具查库算价与流式写信
        </div>
      </div>

      <div class="rounded-xl bg-white border border-slate-200 p-4 shadow-2xs">
        <div class="flex items-center justify-between text-xs text-slate-500">
          <span>累计 Token 与估算成本</span>
          <Coins class="w-4 h-4 text-amber-500" />
        </div>
        <div class="mt-2 text-2xl font-bold text-slate-900 font-mono">
          ¥{{ stats.estimated_cost_cny.toFixed(4) }}
        </div>
        <div class="mt-1 text-[11px] text-slate-500 font-mono">
          {{ stats.total_tokens.toLocaleString() }} tokens ({{ stats.total_prompt_tokens }} in / {{ stats.total_completion_tokens }} out)
        </div>
      </div>

      <div class="rounded-xl bg-white border border-slate-200 p-4 shadow-2xs">
        <div class="flex items-center justify-between text-xs text-slate-500">
          <span>累计报价单总额</span>
          <DollarSign class="w-4 h-4 text-emerald-500" />
        </div>
        <div class="mt-2 text-2xl font-bold text-emerald-700 font-mono">
          ${{ stats.total_quote_amount.toLocaleString("en-US", { minimumFractionDigits: 2 }) }}
        </div>
        <div class="mt-1 text-[11px] text-slate-500">
          共生成 {{ stats.total_quotes }} 份正式报价单
        </div>
      </div>
    </div>

    <div
      v-if="error"
      class="rounded-lg bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700"
    >
      {{ error }}
    </div>

    <!-- T4.1 Kanban Columns -->
    <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4 items-start">
      <div
        v-for="col in columns"
        :key="col.status"
        class="rounded-xl bg-slate-100/80 border border-slate-200 border-t-4 p-3 space-y-3 min-h-[380px]"
        :class="col.accentClass"
        @dragover.prevent
        @drop.prevent="handleDrop(col.status)"
      >
        <div class="flex items-center justify-between px-1">
          <h2 class="text-sm font-semibold text-slate-800">{{ col.title }}</h2>
          <span
            class="rounded-full px-2 py-0.5 text-xs font-mono font-medium"
            :class="col.badgeClass"
          >
            {{ groupedInquiries[col.status].length }}
          </span>
        </div>

        <div
          v-if="groupedInquiries[col.status].length === 0"
          class="rounded-lg border border-dashed border-slate-300 p-6 text-center text-xs text-slate-400"
        >
          拖拽询盘卡片至此列
        </div>

        <article
          v-for="inq in groupedInquiries[col.status]"
          :key="inq.id"
          draggable="true"
          class="rounded-lg bg-white border border-slate-200 p-3.5 shadow-2xs hover:border-indigo-300 transition-colors space-y-2.5 cursor-grab active:cursor-grabbing"
          @dragstart="handleDragStart(inq.id)"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="text-sm font-semibold text-slate-900 truncate">
                {{ inq.customer_name || inq.customer_email || "未命名海外客户" }}
              </div>
              <div class="flex items-center gap-1.5 mt-0.5 text-[11px] text-slate-500">
                <Globe class="w-3 h-3" />
                <span>{{ inq.detected_lang || "待识别" }}</span>
                <span>·</span>
                <span>{{ formatDate(inq.created_at) }}</span>
              </div>
            </div>
            <button
              type="button"
              class="p-1 rounded text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 shrink-0"
              title="在工作台中打开"
              @click="openInWorkbench(inq.id)"
            >
              <ArrowUpRight class="w-4 h-4" />
            </button>
          </div>

          <p class="text-xs text-slate-600 line-clamp-2 leading-relaxed">
            {{ inq.translated_zh || inq.raw_email }}
          </p>

          <div
            v-if="inq.latest_quote"
            class="rounded bg-emerald-50 border border-emerald-200 px-2.5 py-1.5 flex items-center justify-between text-xs font-mono"
          >
            <span class="text-emerald-700">{{ inq.latest_quote.incoterm }}</span>
            <span class="font-semibold text-emerald-900">
              {{ inq.latest_quote.currency }} {{ Number(inq.latest_quote.total_amount).toFixed(2) }}
            </span>
          </div>

          <div class="pt-1 border-t border-slate-100 flex items-center justify-between gap-2">
            <select
              :value="inq.status"
              class="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] text-slate-700 focus:border-indigo-500 focus:outline-none"
              @change="handleStatusSelect(inq.id, $event)"
            >
              <option value="pending">待报价</option>
              <option value="quoted">已报价</option>
              <option value="following">跟进中</option>
              <option value="won">已成单</option>
              <option value="lost">已流失</option>
            </select>

            <button
              type="button"
              class="text-xs font-medium text-indigo-600 hover:text-indigo-700"
              @click="openInWorkbench(inq.id)"
            >
              回溯工作台
            </button>
          </div>
        </article>
      </div>
    </div>
  </section>
</template>
