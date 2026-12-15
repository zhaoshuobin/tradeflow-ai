<script setup lang="ts">
import { Sparkles } from "lucide-vue-next";
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-slate-50 p-6">
    <div class="max-w-md w-full rounded-xl bg-white p-8 shadow-sm border border-slate-200 text-center space-y-3">
      <div class="mx-auto w-12 h-12 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
        <Sparkles class="w-6 h-6" />
      </div>
      <h1 class="text-xl font-semibold text-slate-900">TradeFlow AI</h1>
      <p class="text-sm text-slate-600">
        前端项目骨架初始化完成（Vue 3 + TypeScript + Tailwind CSS + Pinia）。
      </p>
    </div>
  </div>
</template>
