# TradeFlow AI - 数据库与接口契约

## 1. 数据库表设计（PostgreSQL 16 + pgvector）
初始化时必须执行：`CREATE EXTENSION IF NOT EXISTS vector;`

### 1.1 `products`（产品目录与阶梯价表）
| 字段名 | 类型 | 约束 / 说明 |
| :--- | :--- | :--- |
| `id` | `UUID` | PK |
| `owner_id` | `VARCHAR(64)` | 默认 `'demo_user'`，索引 |
| `sku` | `VARCHAR(64)` | UNIQUE, NOT NULL（如 `LED-WP-50W`） |
| `name_en` | `VARCHAR(255)` | NOT NULL（英文品名） |
| `name_zh` | `VARCHAR(255)` | NOT NULL（中文品名） |
| `specs` | `JSONB` | 规格参数，如 `{"power": "50W", "ip_rating": "IP66", "cert": ["CE", "RoHS"]}` |
| `moq_tiers` | `JSONB` | 阶梯价数组，如 `[{"min_qty": 100, "unit_price_usd": 12.5}, {"min_qty": 500, "unit_price_usd": 10.2}]` |
| `pcs_per_carton` | `INTEGER` | 每箱装箱数 |
| `carton_cbm` | `NUMERIC(10,4)` | 单箱体积（立方米） |
| `carton_weight_kg` | `NUMERIC(10,2)` | 单箱毛重（kg） |
| `hs_code` | `VARCHAR(32)` | 海关编码（可选） |
| `embedding` | `VECTOR(1024)` | 品名 + 规格拼接后的语义向量 |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | 自动维护 |

### 1.2 `knowledge_documents` & `knowledge_chunks`（RAG 企业知识库）
- **`knowledge_documents`**：`id (UUID PK)`, `owner_id`, `filename (VARCHAR)`, `file_type (VARCHAR)`, `status (VARCHAR: pending/processing/ready/failed)`, `chunk_count (INT)`, `error_msg (TEXT)`, `created_at`
- **`knowledge_chunks`**：
  - `id (UUID PK)`
  - `document_id (UUID FK -> knowledge_documents.id ON DELETE CASCADE)`
  - `page_number (INT)`（用于前端引用溯源展示“第 X 页”）
  - `content (TEXT)`
  - `embedding (VECTOR(1024))`
  - **检索约定**：使用 `pgvector` 余弦距离 + Postgres 关键词匹配（`ILIKE` / `tsvector`）做 RRF 混合排序。

### 1.3 `inquiries`（客户询盘表）
| 字段名 | 类型 | 约束 / 说明 |
| :--- | :--- | :--- |
| `id` | `UUID` | PK |
| `owner_id` | `VARCHAR(64)` | 默认 `'demo_user'` |
| `customer_name` | `VARCHAR(128)` | 从邮件提取或手动编辑 |
| `customer_email` | `VARCHAR(255)` | 可选 |
| `raw_email` | `TEXT` | 原始外语询盘全文 |
| `detected_lang` | `VARCHAR(32)` | 如 `Spanish`, `English`, `Arabic` |
| `translated_zh` | `TEXT` | 中文翻译 |
| `parsed_intent` | `JSONB` | 结构化意图：`{incoterm, destination_port, urgency, items: [{query, qty}], questions: [], missing_info: []}` |
| `status` | `VARCHAR(32)` | `pending` / `quoted` / `following` / `won` / `lost` |
| `reply_draft` | `TEXT` | AI 生成的外语回复草稿 |
| `citations` | `JSONB` | 引用溯源列表：`[{doc_name, page_number, snippet}]` |
| `token_usage` | `JSONB` | `{prompt_tokens, completion_tokens, latency_ms}` |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | 自动维护 |

### 1.4 `quotes`（正式报价单表）
| 字段名 | 类型 | 约束 / 说明 |
| :--- | :--- | :--- |
| `id` | `UUID` | PK |
| `inquiry_id` | `UUID` | FK -> `inquiries.id` |
| `quote_no` | `VARCHAR(64)` | UNIQUE（如 `QT-20261215-001`） |
| `incoterm` | `VARCHAR(16)` | `EXW` / `FOB` / `CIF` |
| `destination_port` | `VARCHAR(128)` | 目的港或起运港 |
| `currency` | `VARCHAR(8)` | 默认 `USD` |
| `exchange_rate` | `NUMERIC(10,4)` | 默认 `1.0000` |
| `items` | `JSONB` | 明细：`[{sku, name_en, qty, unit_price, subtotal, cartons, cbm, weight_kg}]` |
| `extra_fee` | `NUMERIC(12,2)` | FOB 港杂费 / 运费附加费（默认 `0`） |
| `total_amount` | `NUMERIC(12,2)` | 后端重算后的总金额 |
| `total_cbm` | `NUMERIC(10,4)` | 总体积 |
| `total_weight_kg` | `NUMERIC(10,2)` | 总毛重 |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | 自动维护 |

---

## 2. 核心接口与 SSE 流式协议契约

### 2.1 核心业务接口清单
- `POST /api/v1/inquiries/analyze`：提交原始外语邮件 + 回复语气（`formal` / `friendly` / `negotiate`），返回 **SSE 流**。
- `GET /api/v1/inquiries` & `PATCH /api/v1/inquiries/{id}`：列表查询、修改跟进状态或保存人工微调后的回复草稿。
- `PATCH /api/v1/quotes/{id}`：业务员微调报价单数量/单价/附加费，后端用 `pricing_engine` 确定性重算总价并落库。
- `GET /api/v1/quotes/{id}/pdf`：返回 `application/pdf` 文件流，供前端下载标准英文报价单。
- `GET/POST/PUT/DELETE /api/v1/products` + `POST /api/v1/products/import`（CSV 批量导入）。
- `POST /api/v1/knowledge/upload` + `GET /api/v1/knowledge/documents` + `DELETE /api/v1/knowledge/{id}`。
- `GET /api/v1/dashboard/stats`：返回询盘统计、转化漏斗、Token 消耗与平均响应耗时。

### 2.2 `/api/v1/inquiries/analyze` 的 SSE 事件格式（前后端严格对齐）
每条事件格式为标准 SSE：`event: <type>\ndata: <json>\n\n`

1. `event: intent` -> `{"inquiry_id": "...", "detected_lang": "Spanish", "translated_zh": "...", "parsed_intent": {...}}`
2. `event: tool_call` -> `{"step": 1, "tool": "search_products", "args": {"query": "50W waterproof LED light"}}`
3. `event: tool_result` -> `{"step": 1, "tool": "search_products", "summary": "匹配到 SKU: LED-WP-50W"}`
4. `event: quote_draft` -> `{"quote_id": "...", "quote_no": "...", "incoterm": "FOB", "items": [...], "total_amount": 5350.00, "total_cbm": 2.45, "total_weight_kg": 420.0}`
5. `event: citations` -> `[{"doc_name": "Outdoor_LED_Catalog_2026.pdf", "page_number": 4, "snippet": "CE & RoHS certified, lead time 15 days for 500pcs."}]`
6. `event: text_delta` -> `{"content": "Estimado cliente,"}`（打字机流式回复正文）
7. `event: done` -> `{"token_usage": {"prompt_tokens": 1200, "completion_tokens": 450, "latency_ms": 3800}}`
8. `event: error` -> `{"message": "错误说明"}`
