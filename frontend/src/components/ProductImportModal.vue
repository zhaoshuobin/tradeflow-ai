<script setup lang="ts">
import { CheckCircle2, Download, FileSpreadsheet, Upload, X } from "lucide-vue-next";
import { ref, watch } from "vue";

import type { ProductImportResult } from "@/types/product";

const props = defineProps<{
  open: boolean;
  submitting: boolean;
  result: ProductImportResult | null;
  errorMessage: string | null;
}>();

const emit = defineEmits<{
  close: [];
  upload: [file: File];
}>();

const selectedFile = ref<File | null>(null);

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      selectedFile.value = null;
    }
  },
);

function handleFileChange(event: Event): void {
  const target = event.target as HTMLInputElement;
  selectedFile.value = target.files?.[0] ?? null;
}

function downloadTemplate(): void {
  const csvSample = [
    "sku,name_en,name_zh,specs,moq_tiers,pcs_per_carton,carton_cbm,carton_weight_kg,hs_code",
    'LED-WP-200W,200W IP66 Stadium LED Floodlight,200W IP66 球场投光灯,"{""power"": ""200W"", ""ip_rating"": ""IP66"", ""cert"": [""CE"", ""RoHS""]}",50:42.5;200:37.8;500:34.2,4,0.0720,21.50,9405429000',
  ].join("\n");

  const blob = new Blob(["\uFEFF" + csvSample], {
    type: "text/csv;charset=utf-8;",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "tradeflow_products_template.csv";
  link.click();
  URL.revokeObjectURL(url);
}

function submitUpload(): void {
  if (!selectedFile.value) return;
  emit("upload", selectedFile.value);
}
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs"
    @click.self="emit('close')"
  >
    <div
      class="bg-white rounded-xl shadow-xl border border-slate-200 w-full max-w-lg overflow-hidden"
    >
      <div class="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <FileSpreadsheet class="w-5 h-5 text-indigo-600" />
          <h2 class="text-lg font-semibold text-slate-900">CSV 批量导入产品</h2>
        </div>
        <button
          type="button"
          class="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          @click="emit('close')"
        >
          <X class="w-5 h-5" />
        </button>
      </div>

      <div class="p-6 space-y-4">
        <div class="rounded-lg bg-slate-50 border border-slate-200 p-3.5 text-xs text-slate-600 space-y-1.5">
          <p class="font-medium text-slate-800">导入说明：</p>
          <p>• 按 <code class="font-mono text-indigo-600">sku</code> 自动幂等更新（已存在则更新，不存在则新建）。</p>
          <p>• <code class="font-mono">moq_tiers</code> 支持简写 <code class="font-mono">100:12.5;500:10.2</code> 或标准 JSON 数组。</p>
          <button
            type="button"
            class="mt-1 inline-flex items-center gap-1.5 text-indigo-600 hover:text-indigo-700 font-medium"
            @click="downloadTemplate"
          >
            <Download class="w-3.5 h-3.5" />
            下载示例 CSV 模板
          </button>
        </div>

        <label
          class="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/50 px-6 py-8 cursor-pointer hover:border-indigo-400 hover:bg-indigo-50/30 transition-colors"
        >
          <Upload class="w-7 h-7 text-slate-400 mb-2" />
          <span class="text-sm font-medium text-slate-700">
            {{ selectedFile ? selectedFile.name : "点击选择 UTF-8 编码的 CSV 文件" }}
          </span>
          <span class="text-xs text-slate-400 mt-1">
            {{
              selectedFile
                ? `${(selectedFile.size / 1024).toFixed(1)} KB`
                : "仅支持 .csv 文件"
            }}
          </span>
          <input
            type="file"
            accept=".csv,text/csv"
            class="hidden"
            @change="handleFileChange"
          />
        </label>

        <div
          v-if="errorMessage"
          class="rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-sm text-rose-700"
        >
          {{ errorMessage }}
        </div>

        <div
          v-if="result"
          class="rounded-lg bg-emerald-50 border border-emerald-200 p-3.5 space-y-2"
        >
          <div class="flex items-center gap-2 text-sm font-medium text-emerald-800">
            <CheckCircle2 class="w-4 h-4" />
            导入完成：新增 {{ result.created }} 条，更新 {{ result.updated }} 条，失败
            {{ result.failed }} 条
          </div>
          <ul
            v-if="result.errors.length > 0"
            class="max-h-32 overflow-y-auto text-xs text-rose-700 space-y-1 bg-white/80 rounded p-2 border border-rose-200"
          >
            <li v-for="(err, idx) in result.errors" :key="idx">
              第 {{ err.row }} 行 {{ err.sku ? `(${err.sku})` : "" }}：{{ err.message }}
            </li>
          </ul>
        </div>
      </div>

      <div class="px-6 py-4 bg-slate-50 border-t border-slate-200 flex justify-end gap-3">
        <button
          type="button"
          class="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          @click="emit('close')"
        >
          关闭
        </button>
        <button
          type="button"
          :disabled="!selectedFile || submitting"
          class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          @click="submitUpload"
        >
          {{ submitting ? "导入中..." : "开始导入" }}
        </button>
      </div>
    </div>
  </div>
</template>
