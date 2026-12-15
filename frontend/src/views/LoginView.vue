<script setup lang="ts">
import { ArrowRight, Loader2, ShieldCheck, Sparkles, Zap } from "lucide-vue-next";
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";

import { useAuthStore } from "@/stores/auth";

const router = useRouter();
const authStore = useAuthStore();

const mode = ref<"login" | "register">("login");

const loginForm = reactive({
  username: "",
  password: "",
});

const registerForm = reactive({
  username: "",
  email: "",
  full_name: "",
  password: "",
});

async function handleDemoLogin(): Promise<void> {
  try {
    await authStore.loginAsDemo();
    await router.replace({ name: "workbench" });
  } catch {
    // Error is shown via authStore.error
  }
}

async function handleLoginSubmit(): Promise<void> {
  try {
    await authStore.login({
      username: loginForm.username,
      password: loginForm.password,
    });
    await router.replace({ name: "workbench" });
  } catch {
    // Error is shown via authStore.error
  }
}

async function handleRegisterSubmit(): Promise<void> {
  try {
    await authStore.register({
      username: registerForm.username,
      email: registerForm.email,
      full_name: registerForm.full_name,
      password: registerForm.password,
    });
    await router.replace({ name: "workbench" });
  } catch {
    // Error is shown via authStore.error
  }
}
</script>

<template>
  <div class="min-h-screen bg-slate-950 flex items-center justify-center p-4">
    <div class="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 rounded-2xl overflow-hidden shadow-2xl border border-slate-800 bg-white">
      <!-- Left Hero Panel -->
      <div class="lg:col-span-5 bg-slate-900 text-slate-100 p-8 flex flex-col justify-between">
        <div class="space-y-4">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl bg-indigo-500/20 text-indigo-400 flex items-center justify-center ring-1 ring-indigo-500/30">
              <Sparkles class="w-5 h-5" />
            </div>
            <div>
              <div class="font-semibold text-lg text-white">TradeFlow AI</div>
              <div class="text-xs text-slate-400">B2B 外贸智能询盘与报价工作台</div>
            </div>
          </div>

          <h1 class="text-2xl font-bold text-white leading-snug pt-2">
            30 秒完成多语种询盘解析、阶梯算价与 PDF 报价单
          </h1>
          <p class="text-xs text-slate-400 leading-relaxed">
            大模型专注理解与写作，纯 Python 确定性引擎负责查库与算价，结合 pgvector RRF 混合检索实现页码级溯源。
          </p>
        </div>

        <div class="mt-8 space-y-2.5 text-xs text-slate-300">
          <div class="flex items-center gap-2">
            <ShieldCheck class="w-4 h-4 text-emerald-400 shrink-0" />
            <span>多租户数据隔离（JWT + owner_id）</span>
          </div>
          <div class="flex items-center gap-2">
            <ShieldCheck class="w-4 h-4 text-emerald-400 shrink-0" />
            <span>内置 10 款外贸产品与 3 封英/西/德语示例询盘</span>
          </div>
        </div>
      </div>

      <!-- Right Auth Form Panel -->
      <div class="lg:col-span-7 p-8 space-y-6">
        <!-- Prominent One-Click Demo Account CTA -->
        <div class="rounded-xl bg-indigo-50 border border-indigo-200 p-4 space-y-2.5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-indigo-900">
              面试官 / 快速预览通道
            </span>
            <span class="rounded-full bg-indigo-100 px-2 py-0.5 text-[11px] font-mono text-indigo-700">
              demo_user
            </span>
          </div>
          <p class="text-xs text-indigo-700">
            无需注册，一键免密登录演示账号，直接浏览预置产品库、多语种示例询盘与看板。
          </p>
          <button
            type="button"
            :disabled="authStore.loading"
            class="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 shadow-sm transition-colors disabled:opacity-50"
            @click="handleDemoLogin"
          >
            <Loader2 v-if="authStore.loading" class="w-4 h-4 animate-spin" />
            <Zap v-else class="w-4 h-4" />
            <span>一键体验演示账号</span>
            <ArrowRight class="w-4 h-4" />
          </button>
        </div>

        <div class="relative flex items-center">
          <div class="flex-grow border-t border-slate-200" />
          <span class="mx-3 text-xs text-slate-400">或使用个人账号</span>
          <div class="flex-grow border-t border-slate-200" />
        </div>

        <!-- Mode Tabs -->
        <div class="grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-xs font-medium">
          <button
            type="button"
            class="py-2 rounded-md transition-colors"
            :class="
              mode === 'login'
                ? 'bg-white text-slate-900 shadow-2xs'
                : 'text-slate-500 hover:text-slate-800'
            "
            @click="mode = 'login'; authStore.error = null"
          >
            账号登录
          </button>
          <button
            type="button"
            class="py-2 rounded-md transition-colors"
            :class="
              mode === 'register'
                ? 'bg-white text-slate-900 shadow-2xs'
                : 'text-slate-500 hover:text-slate-800'
            "
            @click="mode = 'register'; authStore.error = null"
          >
            注册新账号
          </button>
        </div>

        <div
          v-if="authStore.error"
          class="rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-700"
        >
          {{ authStore.error }}
        </div>

        <!-- Login Form -->
        <form
          v-if="mode === 'login'"
          class="space-y-4"
          @submit.prevent="handleLoginSubmit"
        >
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              用户名或邮箱
            </label>
            <input
              v-model="loginForm.username"
              type="text"
              required
              placeholder="demo_user 或 your@company.com"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              密码
            </label>
            <input
              v-model="loginForm.password"
              type="password"
              required
              placeholder="请输入密码"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <button
            type="submit"
            :disabled="authStore.loading"
            class="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {{ authStore.loading ? "登录中..." : "登录工作台" }}
          </button>
        </form>

        <!-- Register Form -->
        <form
          v-else
          class="space-y-3.5"
          @submit.prevent="handleRegisterSubmit"
        >
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-medium text-slate-700 mb-1">
                用户名 *
              </label>
              <input
                v-model="registerForm.username"
                type="text"
                minlength="3"
                required
                placeholder="如 alice_export"
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label class="block text-xs font-medium text-slate-700 mb-1">
                姓名 / 公司称呼
              </label>
              <input
                v-model="registerForm.full_name"
                type="text"
                placeholder="如 Alice Chen"
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              工作邮箱 *
            </label>
            <input
              v-model="registerForm.email"
              type="email"
              required
              placeholder="alice@export-company.com"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              密码（至少 6 位） *
            </label>
            <input
              v-model="registerForm.password"
              type="password"
              minlength="6"
              required
              placeholder="请设置登录密码"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <button
            type="submit"
            :disabled="authStore.loading"
            class="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {{ authStore.loading ? "创建中..." : "注册并进入工作台" }}
          </button>
        </form>
      </div>
    </div>
  </div>
</template>
