<script setup lang="ts">
import { Package } from "lucide-vue-next";
</script>

<template>
  <section class="p-6 space-y-4">
    <header class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
        <Package class="w-5 h-5" />
      </div>
      <div>
        <h1 class="text-xl font-semibold text-slate-900">产品目录与阶梯价库</h1>
        <p class="text-sm text-slate-500">
          管理 SKU、MOQ 阶梯单价、箱规体积毛重与 CSV 批量导入（Phase 1 / T1.2 实现）
        </p>
      </div>
    </header>
  </section>
</template>
