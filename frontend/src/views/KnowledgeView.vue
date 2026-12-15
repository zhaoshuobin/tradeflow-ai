<script setup lang="ts">
import { BookOpen } from "lucide-vue-next";
</script>

<template>
  <section class="p-6 space-y-4">
    <header class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center">
        <BookOpen class="w-5 h-5" />
      </div>
      <div>
        <h1 class="text-xl font-semibold text-slate-900">企业 RAG 知识库</h1>
        <p class="text-sm text-slate-500">
          上传 PDF / Markdown 产品手册与认证资料，支持按页切片向量化与混合检索（Phase 1 / T1.4 实现）
        </p>
      </div>
    </header>
  </section>
</template>
