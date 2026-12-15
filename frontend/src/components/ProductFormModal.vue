<script setup lang="ts">
import { Plus, Trash2, X } from "lucide-vue-next";
import { computed, reactive, ref, watch } from "vue";

import type {
  MoqTier,
  Product,
  ProductCreatePayload,
  SpecValue,
} from "@/types/product";

interface SpecRow {
  key: string;
  value: string;
}

const props = defineProps<{
  open: boolean;
  product: Product | null;
  submitting: boolean;
}>();

const emit = defineEmits<{
  close: [];
  submit: [payload: ProductCreatePayload];
}>();

const form = reactive({
  sku: "",
  name_en: "",
  name_zh: "",
  hs_code: "",
  pcs_per_carton: 10,
  carton_cbm: 0.05,
  carton_weight_kg: 15,
});

const moqTiers = ref<MoqTier[]>([]);
const specRows = ref<SpecRow[]>([]);
const validationError = ref<string | null>(null);

const isEditMode = computed(() => props.product !== null);

function resetForm(product: Product | null): void {
  validationError.value = null;
  if (product) {
    form.sku = product.sku;
    form.name_en = product.name_en;
    form.name_zh = product.name_zh;
    form.hs_code = product.hs_code ?? "";
    form.pcs_per_carton = product.pcs_per_carton;
    form.carton_cbm = Number(product.carton_cbm);
    form.carton_weight_kg = Number(product.carton_weight_kg);
    moqTiers.value = product.moq_tiers.map((t) => ({
      min_qty: Number(t.min_qty),
      unit_price_usd: Number(t.unit_price_usd),
    }));
    specRows.value = Object.entries(product.specs ?? {}).map(([k, v]) => ({
      key: k,
      value: Array.isArray(v) ? v.join(", ") : String(v),
    }));
  } else {
    form.sku = "";
    form.name_en = "";
    form.name_zh = "";
    form.hs_code = "";
    form.pcs_per_carton = 10;
    form.carton_cbm = 0.05;
    form.carton_weight_kg = 15;
    moqTiers.value = [
      { min_qty: 100, unit_price_usd: 12.5 },
      { min_qty: 500, unit_price_usd: 10.2 },
    ];
    specRows.value = [
      { key: "power", value: "" },
      { key: "ip_rating", value: "" },
      { key: "cert", value: "CE, RoHS" },
    ];
  }
}

watch(
  () => [props.open, props.product] as const,
  ([isOpen, product]) => {
    if (isOpen) {
      resetForm(product);
    }
  },
  { immediate: true },
);

function addTier(): void {
  const lastQty =
    moqTiers.value.length > 0
      ? moqTiers.value[moqTiers.value.length - 1].min_qty
      : 0;
  const lastPrice =
    moqTiers.value.length > 0
      ? moqTiers.value[moqTiers.value.length - 1].unit_price_usd
      : 10;
  moqTiers.value.push({
    min_qty: lastQty > 0 ? lastQty * 2 : 100,
    unit_price_usd: Math.max(0.5, Number((lastPrice * 0.9).toFixed(2))),
  });
}

function removeTier(index: number): void {
  moqTiers.value.splice(index, 1);
}

function addSpecRow(): void {
  specRows.value.push({ key: "", value: "" });
}

function removeSpecRow(index: number): void {
  specRows.value.splice(index, 1);
}

function handleSubmit(): void {
  validationError.value = null;

  if (!form.sku.trim() || !form.name_en.trim() || !form.name_zh.trim()) {
    validationError.value = "SKU、英文品名和中文品名为必填项。";
    return;
  }
  if (
    form.pcs_per_carton < 1 ||
    form.carton_cbm <= 0 ||
    form.carton_weight_kg <= 0
  ) {
    validationError.value = "装箱数、单箱体积和单箱毛重必须大于 0。";
    return;
  }

  const seenQtys = new Set<number>();
  const cleanedTiers: MoqTier[] = [];
  for (const tier of moqTiers.value) {
    const qty = Math.floor(Number(tier.min_qty));
    const price = Number(tier.unit_price_usd);
    if (!Number.isFinite(qty) || qty < 1 || !Number.isFinite(price) || price <= 0) {
      validationError.value = "所有阶梯价的起订量须 >= 1 且单价须 > 0。";
      return;
    }
    if (seenQtys.has(qty)) {
      validationError.value = `MOQ 阶梯价中存在重复的起订量：${qty}`;
      return;
    }
    seenQtys.add(qty);
    cleanedTiers.push({ min_qty: qty, unit_price_usd: price });
  }
  cleanedTiers.sort((a, b) => a.min_qty - b.min_qty);

  const specs: Record<string, SpecValue> = {};
  for (const row of specRows.value) {
    const key = row.key.trim();
    const val = row.value.trim();
    if (!key || !val) continue;
    if (key === "cert" && val.includes(",")) {
      specs[key] = val
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
    } else {
      specs[key] = val;
    }
  }

  emit("submit", {
    sku: form.sku.trim(),
    name_en: form.name_en.trim(),
    name_zh: form.name_zh.trim(),
    hs_code: form.hs_code.trim() || null,
    pcs_per_carton: Math.floor(Number(form.pcs_per_carton)),
    carton_cbm: Number(form.carton_cbm),
    carton_weight_kg: Number(form.carton_weight_kg),
    moq_tiers: cleanedTiers,
    specs,
  });
}
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs"
    @click.self="emit('close')"
  >
    <div
      class="bg-white rounded-xl shadow-xl border border-slate-200 w-full max-w-2xl max-h-[90vh] flex flex-col"
    >
      <div class="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
        <div>
          <h2 class="text-lg font-semibold text-slate-900">
            {{ isEditMode ? "编辑产品" : "新增外贸产品" }}
          </h2>
          <p class="text-xs text-slate-500 mt-0.5">
            保存后后台将自动异步生成语义检索向量（Embedding）
          </p>
        </div>
        <button
          type="button"
          class="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          @click="emit('close')"
        >
          <X class="w-5 h-5" />
        </button>
      </div>

      <form
        class="p-6 space-y-5 overflow-y-auto flex-1"
        @submit.prevent="handleSubmit"
      >
        <div
          v-if="validationError"
          class="rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-sm text-rose-700"
        >
          {{ validationError }}
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              SKU 编码 *
            </label>
            <input
              v-model="form.sku"
              type="text"
              required
              placeholder="如 LED-WP-50W"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              HS 海关编码
            </label>
            <input
              v-model="form.hs_code"
              type="text"
              placeholder="如 9405429000"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              英文品名 *
            </label>
            <input
              v-model="form.name_en"
              type="text"
              required
              placeholder="50W IP66 Waterproof Outdoor LED Floodlight"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              中文品名 *
            </label>
            <input
              v-model="form.name_zh"
              type="text"
              required
              placeholder="50W IP66 户外防水 LED 投光灯"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div class="grid grid-cols-3 gap-4">
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              每箱装箱数 (pcs) *
            </label>
            <input
              v-model.number="form.pcs_per_carton"
              type="number"
              min="1"
              step="1"
              required
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              单箱体积 (CBM) *
            </label>
            <input
              v-model.number="form.carton_cbm"
              type="number"
              min="0.0001"
              step="0.0001"
              required
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-700 mb-1">
              单箱毛重 (kg) *
            </label>
            <input
              v-model.number="form.carton_weight_kg"
              type="number"
              min="0.01"
              step="0.01"
              required
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div class="rounded-lg border border-slate-200 p-4 space-y-3 bg-slate-50/60">
          <div class="flex items-center justify-between">
            <div>
              <h3 class="text-sm font-medium text-slate-900">MOQ 阶梯价配置</h3>
              <p class="text-xs text-slate-500">
                报价引擎将按采购数量自动命中对应阶梯单价（自动按起订量升序）
              </p>
            </div>
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-lg bg-white border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              @click="addTier"
            >
              <Plus class="w-3.5 h-3.5" />
              添加阶梯
            </button>
          </div>

          <div v-if="moqTiers.length === 0" class="text-xs text-slate-400 py-2">
            暂无阶梯价，请点击右上角“添加阶梯”。
          </div>

          <div v-else class="space-y-2">
            <div
              v-for="(tier, idx) in moqTiers"
              :key="idx"
              class="flex items-center gap-3 bg-white p-2.5 rounded-lg border border-slate-200"
            >
              <div class="flex-1">
                <label class="block text-[11px] text-slate-500 mb-0.5">
                  起订量 (≥ pcs)
                </label>
                <input
                  v-model.number="tier.min_qty"
                  type="number"
                  min="1"
                  step="1"
                  required
                  class="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm font-mono focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div class="flex-1">
                <label class="block text-[11px] text-slate-500 mb-0.5">
                  单价 (USD)
                </label>
                <input
                  v-model.number="tier.unit_price_usd"
                  type="number"
                  min="0.01"
                  step="0.01"
                  required
                  class="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm font-mono focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <button
                type="button"
                class="mt-4 p-1.5 rounded text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                title="删除此阶梯"
                @click="removeTier(idx)"
              >
                <Trash2 class="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        <div class="rounded-lg border border-slate-200 p-4 space-y-3 bg-slate-50/60">
          <div class="flex items-center justify-between">
            <div>
              <h3 class="text-sm font-medium text-slate-900">规格参数 (Specs)</h3>
              <p class="text-xs text-slate-500">
                `cert` 字段可用英文逗号分隔多个认证（如 `CE, RoHS, UL`）
              </p>
            </div>
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-lg bg-white border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              @click="addSpecRow"
            >
              <Plus class="w-3.5 h-3.5" />
              添加参数
            </button>
          </div>

          <div class="space-y-2">
            <div
              v-for="(row, idx) in specRows"
              :key="idx"
              class="flex items-center gap-2"
            >
              <input
                v-model="row.key"
                type="text"
                placeholder="参数名，如 power"
                class="w-1/3 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono focus:border-indigo-500 focus:outline-none"
              />
              <input
                v-model="row.value"
                type="text"
                placeholder="参数值，如 50W"
                class="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="button"
                class="p-1.5 rounded text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                title="删除参数"
                @click="removeSpecRow(idx)"
              >
                <Trash2 class="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        <div class="pt-2 flex items-center justify-end gap-3 border-t border-slate-200">
          <button
            type="button"
            class="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            @click="emit('close')"
          >
            取消
          </button>
          <button
            type="submit"
            :disabled="submitting"
            class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {{ submitting ? "保存中..." : isEditMode ? "保存修改" : "创建产品" }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
