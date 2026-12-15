import { requestJson } from "@/api/http";
import type {
  Product,
  ProductCreatePayload,
  ProductImportResult,
  ProductListResponse,
  ProductUpdatePayload,
} from "@/types/product";

export function listProducts(params?: {
  q?: string;
  skip?: number;
  limit?: number;
}): Promise<ProductListResponse> {
  const search = new URLSearchParams();
  if (params?.q && params.q.trim()) {
    search.set("q", params.q.trim());
  }
  if (typeof params?.skip === "number") {
    search.set("skip", String(params.skip));
  }
  if (typeof params?.limit === "number") {
    search.set("limit", String(params.limit));
  }
  const queryString = search.toString();
  const path = queryString ? `/products?${queryString}` : "/products";
  return requestJson<ProductListResponse>(path, { method: "GET" });
}

export function createProduct(payload: ProductCreatePayload): Promise<Product> {
  return requestJson<Product>("/products", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateProduct(
  productId: string,
  payload: ProductUpdatePayload,
): Promise<Product> {
  return requestJson<Product>(`/products/${productId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteProduct(productId: string): Promise<void> {
  return requestJson<void>(`/products/${productId}`, {
    method: "DELETE",
  });
}

export function importProductsCsv(file: File): Promise<ProductImportResult> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson<ProductImportResult>("/products/import", {
    method: "POST",
    body: formData,
  });
}
