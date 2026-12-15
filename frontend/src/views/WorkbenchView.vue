<script setup lang="ts">
import { Workflow } from "lucide-vue-next";
</script>

<template>
  <section class="p-6 space-y-4">
    <header class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
        <Workflow class="w-5 h-5" />
      </div>
      <div>
        <h1 class="text-xl font-semibold text-slate-900">智能询盘工作台</h1>
        <p class="text-sm text-slate-500">
          三栏工作流：外语邮件解析 → Agent 工具调用与确定性报价表 → 流式回复与引用溯源
        </p>
      </div>
    </header>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
      <div class="rounded-xl bg-white border border-slate-200 p-5 text-sm text-slate-500">
        左栏：外语询盘输入、示例一键填入与结构化意图卡（Phase 3 实现）
      </div>
      <div class="rounded-xl bg-white border border-slate-200 p-5 text-sm text-slate-500">
        中栏：Agent 调用轨迹时间线与可编辑阶梯价报价单（Phase 3 实现）
      </div>
      <div class="rounded-xl bg-white border border-slate-200 p-5 text-sm text-slate-500">
        右栏：打字机流式外语商务回复与文档引用溯源（Phase 3 实现）
      </div>
    </div>
  </section>
</template>
