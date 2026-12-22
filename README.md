# TradeFlow AI — 外贸智能询盘与报价工作台

[![CI](https://github.com/zhaoshuobin/tradeflow-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/zhaoshuobin/tradeflow-ai/actions/workflows/ci.yml)

> **🌐 在线体验 Demo**：http://198.12.123.221:8080  
> 点击登录页 **「一键体验演示账号」** 即可体验完整询盘解析、确定性报价单与知识库页码溯源；支持左下角 **BYOK（自带 API Key）** 临时接入 DeepSeek 等模型（密钥仅存浏览器 `sessionStorage`，不落盘且具备 SSRF HTTPS 域名白名单、公网限流与演示资产防误删保护）。
>
> **核心工程原则：大模型负责理解与多语种写作，纯 Python 代码负责查库与确定性算价，严禁大模型直接心算报价金额。**

TradeFlow AI 是一个面向 B2B 外贸业务场景的 AI 全栈工作台：输入客户发来的英语 / 西班牙语 / 德语等多语种询盘，系统通过 **原生 OpenAI SDK Function Calling 循环** + **PostgreSQL `pgvector` RRF 混合检索** + **纯 Python `Decimal` 确定性报价引擎**，实时流式（SSE）输出中文翻译、结构化意图、工具调用轨迹、可编辑阶梯报价单、带页码溯源的外语回复邮件以及标准英文 PDF Quotation。

---

## 系统架构

```mermaid
flowchart LR
    U[Vue 3 + TS + Tailwind 工作台] -->|POST SSE fetch ReadableStream| N[Nginx / Vite Proxy<br/>proxy_buffering off]
    N --> API[FastAPI Async API]
    API --> AE[Agent Engine<br/>原生 AsyncOpenAI 3-Step]
    AE -->|JSON Mode & 流式写信| LLM[DeepSeek LLM API]
    AE -->|search_products| DB[(PostgreSQL 16 + pgvector)]
    AE -->|calculate_quote| PE[Pure Python Pricing Engine<br/>Decimal / MOQ / CBM / Incoterm]
    AE -->|search_knowledge_base| RAG[RAG Hybrid Search<br/>pgvector Cosine + ILIKE + RRF]
    RAG --> EMB[解耦 Embedding API<br/>BAAI/bge-m3 1024d]
    RAG --> DB
    API -->|GET /quotes/:id/pdf| PDF[WeasyPrint + Jinja2<br/>quotation.html]
```

## 核心亮点

- **零重型框架依赖**：后端严禁引入 LangChain / LlamaIndex，基于原生 `openai.AsyncOpenAI` 手写 3-Step Agent 状态流（JSON Mode 意图提取 → 最多 5 轮 Tool Calling 防死循环 → 严格基于确定性报价与 RAG 片段的流式多语种写信）。
- **确定性报价引擎（`pricing_engine.py`）**：全链路 `Decimal` + `ROUND_HALF_UP`，自动命中 MOQ 阶梯单价、低于 MOQ 自动告警回退基准价、箱数向上取整、累计 CBM 与毛重、EXW/FOB/CIF 费用与多币种汇率换算，附带 14 组边界条件 `pytest` 单测。
- **LLM 与 Embedding 严格解耦**：对话走 DeepSeek (`deepseek-chat`)，向量化独立配置硅基流动 / 通义千问 `BAAI/bge-m3`（1024 维）；未配置 API Key 时自动支持关键词降级检索与演示模式闭环。
- **RRF 混合检索 + HNSW 向量索引 + Cross-Encoder 精排**：支持 PDF（`pypdf` 按页解析）与 Markdown 滑窗切片（500 字 / 重叠 80 字）；`products` 与 `knowledge_chunks` 均建立 `pgvector` HNSW 余弦索引（`m=16, ef_construction=64`）；RRF 粗排后可选接入 `BAAI/bge-reranker-v2-m3` 精排，前端卡片高亮展示「文档名 · 第 X 页」与 Rerank 分数。
- **多租户 JWT 鉴权与免密演示通道**：完整 `users` 表 + `scrypt` 密码哈希 + JWT 校验，前端登录页内置醒目的「一键体验演示账号」按钮（直达 `demo_user` 预置数据）。
- **生产级 SSE 体验**：前端采用原生 `fetch` + `ReadableStream` 处理粘包、断包与 `AbortController` 取消；生产 Nginx 配置 `proxy_buffering off` 确保逐字打字机推送不卡顿。

---

## 快速启动

### 1. 配置环境变量
```bash
cp .env.example .env
# 填入你的 DeepSeek LLM_API_KEY 与 SiliconFlow/DashScope EMBEDDING_API_KEY
# （不填 Key 也可直接体验本地演示模式：真实数据库检索 + 真实确定性算价 + 模拟流式回复）
```

### 2. Docker Compose 一键生产部署
```bash
docker compose up -d --build
# 初始化 10 条外贸产品与 3 封多语种示例询盘
docker compose exec backend python -m scripts.seed_data
# 访问 http://localhost:8080
```

### 3. 本地开发模式（Windows / macOS / Linux）
1. 启动 PostgreSQL 16+（含 `pgvector` 扩展），并执行迁移与种子数据：
   ```bash
   cd backend
   alembic upgrade head
   python -m scripts.seed_data
   uvicorn app.main:app --reload --port 8000
   ```
2. 启动前端开发服务器：
   ```bash
   cd frontend
   npm install
   npm run dev
   # 访问 http://localhost:5173
   ```

### 4. 运行测试、离线评测与类型检查
```bash
# 后端单元测试（43 项测试：报价引擎边界、Agent Tools、SSE 流、RAG 混合检索与 Rerank、HNSW 索引、PDF 导出、JWT 鉴权）
cd backend && pytest -v

# 运行离线基准评测集（输出 Markdown 评测报告至 backend/evals/latest_report.md）
cd backend && python -m evals.run_eval

# 前端严格 TypeScript 检查与构建
cd frontend && npm run type-check && npm run build
```

### 5. 离线评测基准（`backend/evals/latest_report.md`）

| 评测维度 | 用例数 | 实测得分 | 说明 |
| :--- | :---: | :---: | :--- |
| 确定性报价引擎 (`pricing_engine`) | 6 | **6/6 (100.0%)** | MOQ 阶梯、低于 MOQ 告警、向上取整箱数、EXW/FOB/CIF 与 EUR 汇率零误差 |
| 多语种产品目录检索 | 6 | **Recall@3 100.0% / MRR 1.000** | 英/西/德/中混排询盘精准匹配 SKU |
| RAG 混合检索与页码溯源 | 6 | **Recall@3 100.0% / Page@1 100.0% / MRR 1.000** | 精准定位文档页码与关键词（本地平均检索耗时 `~2.2 ms`） |
