export type SpecValue = string | number | boolean | string[];

export interface MoqTier {
  min_qty: number;
  unit_price_usd: number;
}

export interface Product {
  id: string;
  owner_id: string;
  sku: string;
  name_en: string;
  name_zh: string;
  specs: Record<string, SpecValue>;
  moq_tiers: MoqTier[];
  pcs_per_carton: number;
  carton_cbm: string;
  carton_weight_kg: string;
  hs_code: string | null;
  has_embedding: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProductCreatePayload {
  sku: string;
  name_en: string;
  name_zh: string;
  specs: Record<string, SpecValue>;
  moq_tiers: MoqTier[];
  pcs_per_carton: number;
  carton_cbm: number;
  carton_weight_kg: number;
  hs_code: string | null;
}

export type ProductUpdatePayload = Partial<ProductCreatePayload>;

export interface ProductListResponse {
  items: Product[];
  total: number;
}

export interface ProductImportError {
  row: number;
  sku: string | null;
  message: string;
}

export interface ProductImportResult {
  created: number;
  updated: number;
  failed: number;
  errors: ProductImportError[];
}
