<script setup lang="ts">
import { ArrowRight, Loader2, ShieldCheck } from "lucide-vue-next";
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
  <div class="min-h-screen bg-[#F8F9FA] flex items-center justify-center p-4">
    <div class="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 rounded-xl overflow-hidden shadow-lg border border-slate-200 bg-white">
      <!-- Left Brand Panel -->
      <div class="lg:col-span-5 bg-slate-900 text-slate-100 p-8 flex flex-col justify-between">
        <div class="space-y-4">
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-md bg-white text-slate-900 flex items-center justify-center font-mono text-xs font-bold">
              TF
            </div>
            <div>
              <div class="font-semibold text-base text-white leading-tight">TradeFlow</div>
              <div class="text-xs text-slate-400">B2B 外贸询盘与报价工作台</div>
            </div>
          </div>

          <h1 class="text-xl font-semibold text-white leading-snug pt-3">
            多语种询盘解析、精准阶梯报价与合规回函一体化平台
          </h1>
          <p class="text-xs text-slate-400 leading-relaxed">
            面向出口制造与贸易团队，自动解析客户外语 RFQ 邮件、核算阶梯单价与装箱体积，并基于企业认证文档生成可溯源报价回函。
          </p>
        </div>

        <div class="mt-8 space-y-2.5 text-xs text-slate-300">
          <div class="flex items-center gap-2">
            <ShieldCheck class="w-4 h-4 text-emerald-400 shrink-0" />
            <span>独立工作空间数据隔离</span>
          </div>
          <div class="flex items-center gap-2">
            <ShieldCheck class="w-4 h-4 text-emerald-400 shrink-0" />
            <span>支持英文 PDF 报价单与多语种回函导出</span>
          </div>
        </div>
      </div>

      <!-- Right Auth Form Panel -->
      <div class="lg:col-span-7 p-8 space-y-6">
        <!-- Quick Sandbox Access -->
        <div class="rounded-lg bg-slate-50 border border-slate-200 p-4 space-y-2.5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-slate-900">
              体验沙盒环境
            </span>
            <span class="rounded bg-slate-200/80 px-2 py-0.5 text-[11px] font-mono text-slate-700">
              demo_user
            </span>
          </div>
          <p class="text-xs text-slate-500">
            无需注册，一键进入预置产品目录、外贸政策库与多语种询盘的完整工作台。
          </p>
          <button
            type="button"
            :disabled="authStore.loading"
            class="w-full inline-flex items-center justify-center gap-2 rounded-md bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition-colors disabled:opacity-50"
            @click="handleDemoLogin"
          >
            <Loader2 v-if="authStore.loading" class="w-3.5 h-3.5 animate-spin" />
            <span>一键进入体验工作台</span>
            <ArrowRight class="w-3.5 h-3.5" />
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
