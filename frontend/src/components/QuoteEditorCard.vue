<script setup lang="ts">
import { Calculator, FileDown, Loader2 } from "lucide-vue-next";
import { ref, watch } from "vue";

import { getQuotePdfUrl } from "@/api/inquiries";
import type {
  Incoterm,
  QuoteDraftEventData,
  QuoteLineItem,
} from "@/types/workbench";

const props = defineProps<{
  quote: QuoteDraftEventData;
  saving: boolean;
}>();

const emit = defineEmits<{
  recalculate: [
    payload: { incoterm: Incoterm; extra_fee: number; items: QuoteLineItem[] },
  ];
}>();

const localIncoterm = ref<Incoterm>(props.quote.incoterm);
const localExtraFee = ref<number>(props.quote.extra_fee);
const localItems = ref<QuoteLineItem[]>([]);

watch(
  () => props.quote,
  (q) => {
    localIncoterm.value = q.incoterm;
    localExtraFee.value = Number(q.extra_fee);
    localItems.value = q.items.map((item) => ({ ...item }));
  },
  { immediate: true, deep: true },
);

function triggerRecalculate(): void {
  const validItems = localItems.value.map((item) => ({
    ...item,
    qty: Math.max(1, Math.floor(Number(item.qty) || 1)),
    unit_price: Math.max(0.01, Number(item.unit_price) || 0.01),
  }));
  emit("recalculate", {
    incoterm: localIncoterm.value,
    extra_fee: Math.max(0, Number(localExtraFee.value) || 0),
    items: validItems,
  });
}

function downloadPdf(): void {
  window.open(getQuotePdfUrl(props.quote.quote_id), "_blank", "noopener");
}
</script>

<template>
  <div class="rounded-xl bg-white border border-slate-200 shadow-2xs overflow-hidden">
    <div class="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <Calculator class="w-4 h-4 text-emerald-600" />
        <span class="text-sm font-semibold text-slate-900">确定性报价单</span>
        <span class="font-mono text-xs rounded bg-slate-200/80 px-1.5 py-0.5 text-slate-700">
          {{ quote.quote_no }}
        </span>
      </div>

      <div class="flex items-center gap-2">
        <span
          v-if="saving"
          class="inline-flex items-center gap-1 text-xs text-indigo-600"
        >
          <Loader2 class="w-3.5 h-3.5 animate-spin" />
          重算中...
        </span>
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          @click="downloadPdf"
        >
          <FileDown class="w-3.5 h-3.5" />
          导出 PDF
        </button>
      </div>
    </div>

    <div class="p-4 space-y-3">
      <div class="grid grid-cols-2 gap-3 text-xs">
        <div>
          <label class="block text-slate-500 mb-1">贸易条款 (Incoterm)</label>
          <select
            v-model="localIncoterm"
            class="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium focus:border-indigo-500 focus:outline-none"
            @change="triggerRecalculate"
          >
            <option value="EXW">EXW</option>
            <option value="FOB">FOB</option>
            <option value="CIF">CIF</option>
          </select>
        </div>
        <div>
          <label class="block text-slate-500 mb-1">
            港杂 / 运费附加费 ({{ quote.currency }})
          </label>
          <input
            v-model.number="localExtraFee"
            type="number"
            min="0"
            step="10"
            class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-mono focus:border-indigo-500 focus:outline-none"
            @change="triggerRecalculate"
          />
        </div>
      </div>

      <div class="overflow-x-auto border border-slate-200 rounded-lg">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-slate-50 border-b border-slate-200 text-slate-500">
              <th class="px-2.5 py-2">SKU</th>
              <th class="px-2.5 py-2 w-20">数量</th>
              <th class="px-2.5 py-2 w-24">单价 ({{ quote.currency }})</th>
              <th class="px-2.5 py-2 text-right">小计</th>
              <th class="px-2.5 py-2 text-right">箱/CBM</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-200">
            <tr v-for="item in localItems" :key="item.sku">
              <td class="px-2.5 py-2">
                <div class="font-mono font-semibold text-indigo-700">
                  {{ item.sku }}
                </div>
                <div class="text-[11px] text-slate-500 truncate max-w-[140px]">
                  {{ item.name_en }}
                </div>
              </td>
              <td class="px-2.5 py-2">
                <input
                  v-model.number="item.qty"
                  type="number"
                  min="1"
                  step="1"
                  class="w-16 rounded border border-slate-300 px-1.5 py-1 font-mono text-xs focus:border-indigo-500 focus:outline-none"
                  @change="triggerRecalculate"
                />
              </td>
              <td class="px-2.5 py-2">
                <input
                  v-model.number="item.unit_price"
                  type="number"
                  min="0.01"
                  step="0.01"
                  class="w-20 rounded border border-slate-300 px-1.5 py-1 font-mono text-xs focus:border-indigo-500 focus:outline-none"
                  @change="triggerRecalculate"
                />
              </td>
              <td class="px-2.5 py-2 text-right font-mono font-medium text-slate-900">
                {{ item.subtotal.toFixed(2) }}
              </td>
              <td class="px-2.5 py-2 text-right font-mono text-[11px] text-slate-600">
                <div>{{ item.cartons }} ctns</div>
                <div>{{ item.cbm.toFixed(3) }}m³</div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="rounded-lg bg-emerald-50/80 border border-emerald-200 p-3 flex flex-wrap items-center justify-between gap-2">
        <div class="text-xs text-emerald-800 space-y-0.5 font-mono">
          <div>总体积：{{ quote.total_cbm.toFixed(4) }} CBM</div>
          <div>总毛重：{{ quote.total_weight_kg.toFixed(2) }} kg</div>
        </div>
        <div class="text-right">
          <div class="text-[11px] text-emerald-700">
            {{ quote.incoterm }} {{ quote.destination_port || "" }} 总报价
          </div>
          <div class="text-lg font-bold font-mono text-emerald-900">
            {{ quote.currency }} {{ quote.total_amount.toFixed(2) }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
