import { defineStore } from "pinia";
import { ref } from "vue";

import * as productsApi from "@/api/products";
import type {
  Product,
  ProductCreatePayload,
  ProductImportResult,
  ProductUpdatePayload,
} from "@/types/product";

export const useProductsStore = defineStore("products", () => {
  const items = ref<Product[]>([]);
  const total = ref<number>(0);
  const searchQuery = ref<string>("");
  const loading = ref<boolean>(false);
  const submitting = ref<boolean>(false);
  const error = ref<string | null>(null);

  async function fetchProducts(query?: string): Promise<void> {
    if (typeof query === "string") {
      searchQuery.value = query;
    }
    loading.value = true;
    error.value = null;
    try {
      const response = await productsApi.listProducts({
        q: searchQuery.value,
        limit: 100,
      });
      items.value = response.items;
      total.value = response.total;
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : "加载产品列表失败";
    } finally {
      loading.value = false;
    }
  }

  async function addProduct(payload: ProductCreatePayload): Promise<Product> {
    submitting.value = true;
    try {
      const created = await productsApi.createProduct(payload);
      await fetchProducts();
      return created;
    } finally {
      submitting.value = false;
    }
  }

  async function editProduct(
    productId: string,
    payload: ProductUpdatePayload,
  ): Promise<Product> {
    submitting.value = true;
    try {
      const updated = await productsApi.updateProduct(productId, payload);
      await fetchProducts();
      return updated;
    } finally {
      submitting.value = false;
    }
  }

  async function removeProduct(productId: string): Promise<void> {
    submitting.value = true;
    try {
      await productsApi.deleteProduct(productId);
      await fetchProducts();
    } finally {
      submitting.value = false;
    }
  }

  async function importCsv(file: File): Promise<ProductImportResult> {
    submitting.value = true;
    try {
      const result = await productsApi.importProductsCsv(file);
      await fetchProducts();
      return result;
    } finally {
      submitting.value = false;
    }
  }

  return {
    items,
    total,
    searchQuery,
    loading,
    submitting,
    error,
    fetchProducts,
    addProduct,
    editProduct,
    removeProduct,
    importCsv,
  };
});
