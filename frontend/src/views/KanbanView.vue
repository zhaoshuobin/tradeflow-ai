<script setup lang="ts">
import { KanbanSquare } from "lucide-vue-next";
</script>

<template>
  <section class="p-6 space-y-4">
    <header class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
        <KanbanSquare class="w-5 h-5" />
      </div>
      <div>
        <h1 class="text-xl font-semibold text-slate-900">询盘跟进看板</h1>
        <p class="text-sm text-slate-500">
          按状态追踪历史询盘、转化漏斗、响应耗时与 Token 成本统计（Phase 4 实现）
        </p>
      </div>
    </header>
  </section>
</template>
