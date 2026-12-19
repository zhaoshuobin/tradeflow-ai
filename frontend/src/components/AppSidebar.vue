<script setup lang="ts">
import type { Component } from "vue";
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  BookOpen,
  KanbanSquare,
  KeyRound,
  LogOut,
  Package,
  RefreshCw,
  Sparkles,
  Workflow,
} from "lucide-vue-next";

import { llmConfigState } from "@/api/llmConfig";
import LlmSettingsModal from "@/components/LlmSettingsModal.vue";
import { useAppStore } from "@/stores/app";
import { useAuthStore } from "@/stores/auth";

interface NavItem {
  name: string;
  label: string;
  description: string;
  to: string;
  icon: Component;
}

const navItems: NavItem[] = [
  {
    name: "workbench",
    label: "询盘工作台",
    description: "AI 解析与报价",
    to: "/workbench",
    icon: Workflow,
  },
  {
    name: "products",
    label: "产品目录库",
    description: "SKU 与阶梯价",
    to: "/products",
    icon: Package,
  },
  {
    name: "knowledge",
    label: "企业知识库",
    description: "RAG 文档溯源",
    to: "/knowledge",
    icon: BookOpen,
  },
  {
    name: "kanban",
    label: "询盘看板",
    description: "状态与转化统计",
    to: "/kanban",
    icon: KanbanSquare,
  },
];

const route = useRoute();
const router = useRouter();
const appStore = useAppStore();
const authStore = useAuthStore();
const showLlmSettings = ref(false);

const hasCustomKey = computed(() => Boolean(llmConfigState.apiKey.trim()));

function handleLogout(): void {
  authStore.logout();
  void router.replace({ name: "login" });
}

const statusBadge = computed(() => {
  if (appStore.connectionState === "connected") {
    return {
      dotClass: "bg-emerald-500",
      textClass: "text-emerald-700",
      label: "后端已连通",
    };
  }
  if (appStore.connectionState === "checking") {
    return {
      dotClass: "bg-amber-400 animate-pulse",
      textClass: "text-amber-700",
      label: "正在检测...",
    };
  }
  return {
    dotClass: "bg-rose-500",
    textClass: "text-rose-700",
    label: "后端未连接",
  };
});
</script>

<template>
  <aside
    class="w-64 shrink-0 bg-slate-900 text-slate-100 flex flex-col border-r border-slate-800"
  >
    <div class="px-5 py-5 border-b border-slate-800 flex items-center gap-3">
      <div
        class="w-9 h-9 rounded-lg bg-indigo-500/20 text-indigo-400 flex items-center justify-center ring-1 ring-indigo-500/30"
      >
        <Sparkles class="w-5 h-5" />
      </div>
      <div>
        <div class="font-semibold text-base tracking-tight text-white">
          TradeFlow AI
        </div>
        <div class="text-xs text-slate-400">外贸智能询盘报价台</div>
      </div>
    </div>

    <nav class="flex-1 px-3 py-4 space-y-1">
      <RouterLink
        v-for="item in navItems"
        :key="item.name"
        :to="item.to"
        class="group flex items-center gap-3 px-3 py-2.5 rounded-lg transition-colors"
        :class="
          route.name === item.name
            ? 'bg-indigo-600 text-white shadow-sm'
            : 'text-slate-300 hover:bg-slate-800 hover:text-white'
        "
      >
        <component
          :is="item.icon"
          class="w-5 h-5 shrink-0"
          :class="
            route.name === item.name
              ? 'text-white'
              : 'text-slate-400 group-hover:text-slate-200'
          "
        />
        <div class="min-w-0">
          <div class="text-sm font-medium leading-tight">{{ item.label }}</div>
          <div
            class="text-xs truncate mt-0.5"
            :class="
              route.name === item.name ? 'text-indigo-100' : 'text-slate-400'
            "
          >
            {{ item.description }}
          </div>
        </div>
      </RouterLink>
    </nav>

    <div class="p-4 border-t border-slate-800">
      <div class="rounded-lg bg-slate-800/80 p-3 space-y-2">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <span
              class="w-2.5 h-2.5 rounded-full shrink-0"
              :class="statusBadge.dotClass"
            />
            <span class="text-xs font-medium text-slate-200">
              {{ statusBadge.label }}
            </span>
          </div>
          <button
            type="button"
            class="p-1 rounded text-slate-400 hover:text-white hover:bg-slate-700 transition-colors disabled:opacity-50"
            :disabled="appStore.connectionState === 'checking'"
            title="重新检测后端连通性"
            @click="appStore.checkBackendHealth()"
          >
            <RefreshCw
              class="w-3.5 h-3.5"
              :class="{ 'animate-spin': appStore.connectionState === 'checking' }"
            />
          </button>
        </div>

        <div class="text-[11px] text-slate-400 truncate">
          <template v-if="appStore.connectionState === 'connected'">
            API: {{ appStore.serviceName }}
          </template>
          <template v-else-if="appStore.errorMessage">
            {{ appStore.errorMessage }}
          </template>
          <template v-else>
            GET /api/v1/health
          </template>
        </div>

        <div
          v-if="appStore.lastCheckedAt"
          class="text-[11px] text-slate-500"
        >
          上次检测：{{ appStore.lastCheckedAt }}
        </div>
      </div>

      <button
        type="button"
        class="mt-2.5 w-full rounded-lg bg-slate-800/80 hover:bg-slate-800 px-3 py-2 flex items-center justify-between text-xs transition-colors border border-slate-700/60"
        title="填写或管理临时 API Key（仅存 sessionStorage）"
        @click="showLlmSettings = true"
      >
        <span class="flex items-center gap-2 min-w-0">
          <KeyRound
            class="w-3.5 h-3.5 shrink-0"
            :class="hasCustomKey ? 'text-emerald-400' : 'text-slate-400'"
          />
          <span
            class="truncate"
            :class="hasCustomKey ? 'text-emerald-300 font-medium' : 'text-slate-300'"
          >
            {{ hasCustomKey ? `已启用 · ${llmConfigState.model}` : "演示模式 · 配置 Key" }}
          </span>
        </span>
        <span class="text-[10px] text-slate-500 shrink-0 ml-1">BYOK</span>
      </button>

      <div class="mt-3 flex items-center justify-between px-1 text-xs text-slate-400">
        <span class="font-mono text-slate-200 truncate">
          {{ authStore.user?.username || "demo_user" }}
        </span>
        <button
          type="button"
          class="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-slate-400 hover:text-rose-300 hover:bg-slate-800 transition-colors"
          title="退出登录"
          @click="handleLogout"
        >
          <LogOut class="w-3.5 h-3.5" />
          退出
        </button>
      </div>
    </div>

    <LlmSettingsModal :open="showLlmSettings" @close="showLlmSettings = false" />
  </aside>
</template>
