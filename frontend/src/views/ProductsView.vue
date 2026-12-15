<script setup lang="ts">
import {
  CheckCircle2,
  Clock,
  Edit3,
  Package,
  Plus,
  Search,
  Trash2,
  Upload,
} from "lucide-vue-next";
import { onMounted, ref } from "vue";

import ProductFormModal from "@/components/ProductFormModal.vue";
import ProductImportModal from "@/components/ProductImportModal.vue";
import { useProductsStore } from "@/stores/products";
import type {
  Product,
  ProductCreatePayload,
  ProductImportResult,
  SpecValue,
} from "@/types/product";

const store = useProductsStore();

const searchInput = ref<string>("");
const formModalOpen = ref<boolean>(false);
const editingProduct = ref<Product | null>(null);
const actionError = ref<string | null>(null);

const importModalOpen = ref<boolean>(false);
const importResult = ref<ProductImportResult | null>(null);
const importError = ref<string | null>(null);

let searchTimer: number | null = null;

onMounted(() => {
  void store.fetchProducts();
});

function handleSearchInput(): void {
  if (searchTimer !== null) {
    window.clearTimeout(searchTimer);
  }
  searchTimer = window.setTimeout(() => {
    void store.fetchProducts(searchInput.value);
  }, 250);
}

function openCreateModal(): void {
  actionError.value = null;
  editingProduct.value = null;
  formModalOpen.value = true;
}

function openEditModal(product: Product): void {
  actionError.value = null;
  editingProduct.value = product;
  formModalOpen.value = true;
}

function closeFormModal(): void {
  formModalOpen.value = false;
  editingProduct.value = null;
}

async function handleFormSubmit(payload: ProductCreatePayload): Promise<void> {
  actionError.value = null;
  try {
    if (editingProduct.value) {
      await store.editProduct(editingProduct.value.id, payload);
    } else {
      await store.addProduct(payload);
    }
    closeFormModal();
  } catch (err: unknown) {
    actionError.value = err instanceof Error ? err.message : "保存产品失败";
  }
}

async function handleDelete(product: Product): Promise<void> {
  const confirmed = window.confirm(
    `确认删除产品 ${product.sku}（${product.name_zh}）？此操作不可撤销。`,
  );
  if (!confirmed) return;

  actionError.value = null;
  try {
    await store.removeProduct(product.id);
  } catch (err: unknown) {
    actionError.value = err instanceof Error ? err.message : "删除产品失败";
  }
}

function openImportModal(): void {
  importResult.value = null;
  importError.value = null;
  importModalOpen.value = true;
}

async function handleCsvUpload(file: File): Promise<void> {
  importError.value = null;
  importResult.value = null;
  try {
    importResult.value = await store.importCsv(file);
  } catch (err: unknown) {
    importError.value = err instanceof Error ? err.message : "CSV 导入失败";
  }
}

function formatSpecPreview(specs: Record<string, SpecValue>): string[] {
  return Object.entries(specs)
    .slice(0, 3)
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join("/") : String(v)}`);
}
</script>

<template>
  <section class="p-6 space-y-5 max-w-7xl mx-auto">
    <header class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <div
          class="w-10 h-10 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center border border-emerald-100"
        >
          <Package class="w-5 h-5" />
        </div>
        <div>
          <h1 class="text-xl font-semibold text-slate-900">产品目录与阶梯价库</h1>
          <p class="text-sm text-slate-500">
            共 <span class="font-medium text-slate-700">{{ store.total }}</span> 款外贸产品，报价引擎直接读取此处阶梯价与箱规算价
          </p>
        </div>
      </div>

      <div class="flex items-center gap-2.5">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 shadow-2xs"
          @click="openImportModal"
        >
          <Upload class="w-4 h-4 text-slate-500" />
          CSV 批量导入
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700 shadow-2xs"
          @click="openCreateModal"
        >
          <Plus class="w-4 h-4" />
          新增产品
        </button>
      </div>
    </header>

    <div class="flex items-center gap-3">
      <div class="relative flex-1 max-w-md">
        <Search
          class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
        />
        <input
          v-model="searchInput"
          type="text"
          placeholder="搜索 SKU、英文品名、中文品名或 HS 编码..."
          class="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          @input="handleSearchInput"
        />
      </div>
    </div>

    <div
      v-if="store.error || actionError"
      class="rounded-lg bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700"
    >
      {{ actionError || store.error }}
    </div>

    <div class="rounded-xl bg-white border border-slate-200 shadow-2xs overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-slate-50 border-b border-slate-200 text-xs font-medium text-slate-500 uppercase tracking-wider">
              <th class="px-4 py-3">SKU / 品名</th>
              <th class="px-4 py-3">MOQ 阶梯单价 (USD)</th>
              <th class="px-4 py-3">箱规 (装箱 / CBM / 毛重)</th>
              <th class="px-4 py-3">HS 编码</th>
              <th class="px-4 py-3">检索向量</th>
              <th class="px-4 py-3 text-right">操作</th>
            </tr>
          </thead>

          <tbody class="divide-y divide-slate-200 text-sm">
            <tr v-if="store.loading && store.items.length === 0">
              <td colspan="6" class="px-4 py-12 text-center text-slate-400">
                正在加载产品目录...
              </td>
            </tr>

            <tr v-else-if="store.items.length === 0">
              <td colspan="6" class="px-4 py-12 text-center text-slate-400">
                暂无匹配的外贸产品，请点击右上角“新增产品”或“CSV 批量导入”。
              </td>
            </tr>

            <tr
              v-for="item in store.items"
              :key="item.id"
              class="hover:bg-slate-50/80 transition-colors"
            >
              <td class="px-4 py-3.5 align-top max-w-xs">
                <div class="font-mono text-xs font-semibold text-indigo-600">
                  {{ item.sku }}
                </div>
                <div class="font-medium text-slate-900 mt-0.5 leading-snug">
                  {{ item.name_en }}
                </div>
                <div class="text-xs text-slate-500 mt-0.5">{{ item.name_zh }}</div>
                <div
                  v-if="Object.keys(item.specs).length > 0"
                  class="flex flex-wrap gap-1 mt-1.5"
                >
                  <span
                    v-for="tag in formatSpecPreview(item.specs)"
                    :key="tag"
                    class="inline-flex items-center rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600"
                  >
                    {{ tag }}
                  </span>
                </div>
              </td>

              <td class="px-4 py-3.5 align-top">
                <div class="flex flex-wrap gap-1.5">
                  <span
                    v-for="tier in item.moq_tiers"
                    :key="tier.min_qty"
                    class="inline-flex items-center gap-1 rounded-md bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-xs font-mono text-emerald-800"
                  >
                    <span class="text-emerald-600">{{ tier.min_qty }}+</span>
                    <span class="font-semibold">${{ Number(tier.unit_price_usd).toFixed(2) }}</span>
                  </span>
                  <span
                    v-if="item.moq_tiers.length === 0"
                    class="text-xs text-slate-400"
                  >
                    未配置
                  </span>
                </div>
              </td>

              <td class="px-4 py-3.5 align-top whitespace-nowrap text-xs text-slate-600 font-mono space-y-0.5">
                <div>{{ item.pcs_per_carton }} pcs / ctn</div>
                <div>{{ Number(item.carton_cbm).toFixed(4) }} CBM</div>
                <div>{{ Number(item.carton_weight_kg).toFixed(2) }} kg</div>
              </td>

              <td class="px-4 py-3.5 align-top whitespace-nowrap font-mono text-xs text-slate-600">
                {{ item.hs_code || "-" }}
              </td>

              <td class="px-4 py-3.5 align-top whitespace-nowrap">
                <span
                  v-if="item.has_embedding"
                  class="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700"
                >
                  <CheckCircle2 class="w-3.5 h-3.5" />
                  已向量化
                </span>
                <span
                  v-else
                  class="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600"
                  title="配置 EMBEDDING_API_KEY 后将自动生成"
                >
                  <Clock class="w-3.5 h-3.5" />
                  待生成
                </span>
              </td>

              <td class="px-4 py-3.5 align-top whitespace-nowrap text-right">
                <div class="inline-flex items-center gap-1">
                  <button
                    type="button"
                    class="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                    title="编辑产品"
                    @click="openEditModal(item)"
                  >
                    <Edit3 class="w-4 h-4" />
                  </button>
                  <button
                    type="button"
                    class="p-1.5 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                    title="删除产品"
                    @click="handleDelete(item)"
                  >
                    <Trash2 class="w-4 h-4" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <ProductFormModal
      :open="formModalOpen"
      :product="editingProduct"
      :submitting="store.submitting"
      @close="closeFormModal"
      @submit="handleFormSubmit"
    />

    <ProductImportModal
      :open="importModalOpen"
      :submitting="store.submitting"
      :result="importResult"
      :error-message="importError"
      @close="importModalOpen = false"
      @upload="handleCsvUpload"
    />
  </section>
</template>
