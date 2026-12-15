# TradeFlow AI - 项目开发规范与 Agent 红线

## 1. 项目定位
外贸智能询盘与报价工作台（B2B 外贸场景）。核心原则：**大模型负责理解与写作，纯 Python 代码负责查库与算价，严禁大模型直接心算报价金额。**

## 2. 锁定技术栈（严禁擅自更换或引入未列出的重型框架）
- **前端**：Vue 3 (`<script setup lang="ts">`) + Vite + TypeScript + Tailwind CSS + Pinia + Lucide Icons
  - 禁止使用 Options API，禁止使用 `any` 类型。
  - SSE 流式接口必须使用原生 `fetch` + `ReadableStream` 解析（因为请求是 POST 且带 JSON Body，不要用不支持 POST 的 `EventSource`）。
- **后端**：Python 3.11+ / FastAPI + Pydantic v2 + SQLAlchemy 2.0 (Async) + asyncpg + Alembic
  - **严禁引入 LangChain / LlamaIndex**，统一使用原生 `openai.AsyncOpenAI` SDK 手写清晰的 Agent Tool Calling 循环与混合检索逻辑。
  - PDF 导出使用 `WeasyPrint` + `Jinja2` HTML 模板。
- **模型配置（严格解耦）**：
  - 对话与 Agent：`LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`（默认 DeepSeek `deepseek-chat`）。
  - 文本向量化：`EMBEDDING_BASE_URL` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL`（默认兼容 OpenAI 协议的 `BAAI/bge-m3`，维度 `1024`）。
- **数据库**：PostgreSQL 16 + `pgvector` 插件（通过 Docker Compose 启动）。

## 3. 目录结构约定
```text
tradeflow-ai/
├── docker-compose.yml        # 一键启动 postgres(pgvector)
├── .env.example              # 环境变量模板（含 LLM 与 EMBEDDING 两组配置）
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI 入口与 CORS
│   │   ├── core/             # config.py, database.py, deps.py (含 get_current_user 占位)
│   │   ├── models/           # SQLAlchemy ORM 模型
│   │   ├── schemas/          # Pydantic 入参/出参模型
│   │   ├── api/v1/           # 路由层（保持精简，不写复杂业务逻辑）
│   │   ├── services/         # 业务层：agent_engine.py, rag_service.py, pricing_engine.py, pdf_service.py
│   │   └── templates/        # quotation.html (WeasyPrint 报价单模板)
│   ├── scripts/seed_data.py  # 初始化外贸测试产品与示例询盘脚本
│   └── tests/                # pytest 单元测试（报价引擎必须有完整单测）
└── frontend/
    └── src/
        ├── api/              # 请求与 SSE 流解析封装
        ├── stores/           # Pinia 状态管理
        ├── types/            # 与后端 Schema 严格对齐的 TS 类型
        ├── views/            # WorkbenchView, ProductsView, KnowledgeView, KanbanView
        └── components/       # 业务组件
```

## 4. 权限预留规范（重要）
- MVP 阶段不实现登录页面，但所有核心路由必须注入 `current_user: str = Depends(get_current_user)`。
- `app/core/deps.py` 中的 `get_current_user()` 当前固定返回 `"demo_user"`，方便后期无缝切换 JWT。

## 5. Agent 工作纪律
1. **先给方案再动手**：每个任务开始前，先列出要新建/修改的文件清单与核心思路，等我确认后再写代码。
2. **禁止越权修改**：每次只完成 `TASKS.md` 中指定的单个子任务，不要顺手重构无关文件。
3. **强制自检**：
   - 改完后端必须运行 `pytest` 并确保接口在 FastAPI 启动时不报错。
   - 改完前端必须运行 `npm run type-check`（或 `npx vue-tsc --noEmit`）和 `npm run build` 确保零报错。
4. 完成一个任务后，提醒我将 `TASKS.md` 对应项打勾并提示 `git commit` 信息。
