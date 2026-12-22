<script setup lang="ts">
import type { Component } from "vue";
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  BookOpen,
  KanbanSquare,
  LogOut,
  Package,
  SlidersHorizontal,
  Inbox,
} from "lucide-vue-next";

import { llmConfigState } from "@/api/llmConfig";
import LlmSettingsModal from "@/components/LlmSettingsModal.vue";
import { useAppStore } from "@/stores/app";
import { useAuthStore } from "@/stores/auth";

interface NavItem {
  name: string;
  label: string;
  to: string;
  icon: Component;
}

const navItems: NavItem[] = [
  {
    name: "workbench",
    label: "询盘工作台",
    to: "/workbench",
    icon: Inbox,
  },
  {
    name: "products",
    label: "产品目录",
    to: "/products",
    icon: Package,
  },
  {
    name: "knowledge",
    label: "合规知识库",
    to: "/knowledge",
    icon: BookOpen,
  },
  {
    name: "kanban",
    label: "询盘看板",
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

const statusDotClass = computed(() => {
  if (appStore.connectionState === "connected") return "bg-emerald-500";
  if (appStore.connectionState === "checking") return "bg-amber-400 animate-pulse";
  return "bg-rose-500";
});

const statusTitle = computed(() => {
  if (appStore.connectionState === "connected") return "服务在线（点击刷新）";
  if (appStore.connectionState === "checking") return "正在检测服务...";
  return "服务离线（点击重试）";
});
</script>

<template>
  <aside
    class="w-56 shrink-0 bg-white text-slate-800 flex flex-col border-r border-slate-200 select-none"
  >
    <!-- Brand -->
    <div class="h-14 px-4 border-b border-slate-200 flex items-center gap-2.5">
      <div
        class="w-7 h-7 rounded-md bg-slate-900 text-white flex items-center justify-center font-mono text-xs font-bold tracking-tight"
      >
        TF
      </div>
      <div class="min-w-0">
        <div class="font-semibold text-sm tracking-tight text-slate-900 leading-none">
          TradeFlow
        </div>
        <div class="text-[11px] text-slate-400 mt-0.5 leading-none">外贸询盘报价系统</div>
      </div>
    </div>

    <!-- Navigation -->
    <nav class="flex-1 px-2.5 py-3 space-y-0.5">
      <div class="px-2.5 pb-1.5 text-[11px] font-medium text-slate-400 tracking-wide">
        工作空间
      </div>
      <RouterLink
        v-for="item in navItems"
        :key="item.name"
        :to="item.to"
        class="group flex items-center gap-2.5 px-2.5 py-2 rounded-md text-[13px] transition-colors"
        :class="
          route.name === item.name
            ? 'bg-slate-900 text-white font-medium'
            : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
        "
      >
        <component
          :is="item.icon"
          class="w-4 h-4 shrink-0"
          :class="
            route.name === item.name
              ? 'text-white'
              : 'text-slate-400 group-hover:text-slate-700'
          "
        />
        <span class="truncate">{{ item.label }}</span>
      </RouterLink>
    </nav>

    <!-- Bottom controls -->
    <div class="p-3 border-t border-slate-200 space-y-2">
      <button
        type="button"
        class="w-full rounded-md border border-slate-200 bg-slate-50 hover:bg-slate-100 px-2.5 py-2 flex items-center justify-between text-xs transition-colors"
        title="配置模型 API Key（仅临时保存在当前浏览器会话）"
        @click="showLlmSettings = true"
      >
        <span class="flex items-center gap-2 min-w-0">
          <SlidersHorizontal
            class="w-3.5 h-3.5 shrink-0"
            :class="hasCustomKey ? 'text-emerald-600' : 'text-slate-500'"
          />
          <span
            class="truncate"
            :class="hasCustomKey ? 'text-slate-900 font-medium' : 'text-slate-600'"
          >
            {{ hasCustomKey ? llmConfigState.model : "模型引擎配置" }}
          </span>
        </span>
        <span
          class="w-1.5 h-1.5 rounded-full shrink-0"
          :class="hasCustomKey ? 'bg-emerald-500' : 'bg-slate-300'"
        />
      </button>

      <div class="flex items-center justify-between px-1 pt-0.5 text-xs">
        <button
          type="button"
          class="flex items-center gap-2 min-w-0 text-left hover:opacity-80"
          :title="statusTitle"
          @click="appStore.checkBackendHealth()"
        >
          <span class="w-2 h-2 rounded-full shrink-0" :class="statusDotClass" />
          <span class="font-medium text-slate-700 truncate">
            {{ authStore.user?.username || "demo_user" }}
          </span>
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-1 rounded px-1.5 py-1 text-slate-400 hover:text-slate-900 hover:bg-slate-100 transition-colors"
          title="退出登录"
          @click="handleLogout"
        >
          <LogOut class="w-3.5 h-3.5" />
        </button>
      </div>
    </div>

    <LlmSettingsModal :open="showLlmSettings" @close="showLlmSettings = false" />
  </aside>
</template>
