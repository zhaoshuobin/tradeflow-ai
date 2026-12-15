# TradeFlow AI - 分阶段任务清单

> 执行原则：按顺序逐项推进，每完成一项经人工验收并 `git commit` 后再开下一项。

## Phase 0：基础设施与最小骨架（跑通联调）
- [x] **T0.1** 编写 `docker-compose.yml`（使用 `pgvector/pgvector:pg16` 镜像）和 `.env.example`，初始化 `backend/`（FastAPI + SQLAlchemy Async + Alembic）与 `frontend/`（Vue 3 + TS + Tailwind + Pinia）。
- [x] **T0.2** 按 `SCHEMA.md` 编写全部 SQLAlchemy 模型与初始 Alembic 迁移，配置 `app/core/deps.py` 中的 `get_current_user` 占位依赖，启动数据库验证建表成功。
- [x] **T0.3** 编写 `backend/scripts/seed_data.py`：预置 10 条真实感强的外贸产品数据（如户外 LED 灯具/储能电源，含阶梯价、箱规、HS 编码）和 3 封不同语种（英/西/德）的示例询盘。
- [x] **T0.4** 搭建前端侧边栏主布局（工作台 / 产品库 / 知识库 / 询盘看板 4 个路由）并打通后端 `/api/v1/health` 连通性检查。

## Phase 1：产品库 CRUD 与 RAG 知识库引擎
- [x] **T1.1** 实现 `products` 后端 CRUD 接口及 CSV 批量导入接口；新增/更新产品时异步生成并写入 `embedding` 向量。
- [x] **T1.2** 开发前端 `ProductsView` 页面：支持搜索、新增/编辑产品（含可视化编辑 MOQ 阶梯价）、CSV 导入。
- [x] **T1.3** 实现 `rag_service.py` 与知识库上传接口：支持 PDF（`pypdf`/`pymupdf`）和 Markdown 按页解析、滑窗切片（Chunk Size 500, Overlap 80）、后台异步调用 Embedding API 入库并更新解析状态。
- [x] **T1.4** 实现混合检索方法（`pgvector` 向量相似度 + 关键词过滤 + RRF 融合排序），并开发前端 `KnowledgeView` 上传与状态展示页。

## Phase 2：核心确定性报价引擎 + Agent 状态流（核心亮点）
- [x] **T2.1** 编写纯 Python 的 `pricing_engine.py`：根据 SKU、数量自动命中 MOQ 阶梯单价，计算总箱数（向上取整）、总 CBM、总毛重、EXW/FOB/CIF 费用与汇率换算；**编写 `pytest` 单元测试覆盖边界条件（低于 MOQ、跨阶梯、多 SKU 汇总）**。
- [x] **T2.2** 封装 3 个 Agent Tools：`search_products`、`calculate_quote`、`search_knowledge_base`（带严格 Pydantic 参数校验与友好错误提示）。
- [x] **T2.3** 编写 `agent_engine.py` 与 `POST /api/v1/inquiries/analyze` SSE 接口：
  - Step 1：调用 DeepSeek JSON Mode 提取结构化意图与中文翻译，推送 `intent` 事件。
  - Step 2：运行 Tool Calling 循环（最多 5 轮防死循环），实时推送 `tool_call` / `tool_result` / `quote_draft` / `citations` 事件。
  - Step 3：基于确定性报价结果与检索片段，流式生成目标语种商务邮件（`text_delta`），结束后落库并推送 `done`。

## Phase 3：三栏询盘工作台 + PDF 报价单导出（最强演示页）
- [x] **T3.1** 封装前端原生 `fetch` SSE 流解析器（处理粘包、断包与取消请求 `AbortController`）。
- [x] **T3.2** 开发 `WorkbenchView` 三栏界面：
  - 左栏：邮件输入框 + **3 个“一键填入示例外语询盘”快捷按钮** + 中文翻译与意图标签卡。
  - 中栏：可折叠的 Agent 思考与工具调用轨迹时间线 + **可实时行内编辑的报价单表格**（修改单价/数量/附加费自动调用 `PATCH /api/v1/quotes/{id}` 重算总价）。
  - 右栏：打字机流式外语回复编辑区（支持一键复制、切换语气重新生成）+ 底部高亮的文档引用溯源卡片。
- [x] **T3.3** 编写 `quotation.html` 商务报价单模板与 `pdf_service.py`（WeasyPrint），实现专业英文外贸 Quotation PDF 导出（含公司抬头、报价单号、有效期、明细表、总箱数/CBM/毛重与贸易条款）。

## Phase 4：询盘看板、统计仪表盘与交付打磨
- [ ] **T4.1** 开发 `KanbanView` 页面：按状态（待报价 / 已报价 / 跟进中 / 已成单）展示历史询盘，支持点击回溯到工作台、拖拽或下拉修改状态。
- [ ] **T4.2** 在看板顶部增加轻量统计卡片：累计处理询盘数、平均 Agent 响应耗时、累计 Token 消耗与估算成本（元）。
- [ ] **T4.3** 完善生产级 `docker-compose.yml`（含 Nginx 托管 Vue 打包产物并反向代理 `/api/`，注意关闭 Nginx 对 SSE 的 `proxy_buffering`）和带架构图、演示截图的 `README.md`。

## Phase 5：权限补齐与线上部署（MVP 跑通后执行）
- [ ] **T5.1** 新增 `users` 表与 JWT 登录/注册接口，替换 `app/core/deps.py` 中的 `get_current_user` 为真实 Token 校验。
- [ ] **T5.2** 前端增加登录页，并提供醒目的**“一键体验演示账号”**按钮（直接免密登录 `demo_user` 浏览预置数据），部署到云服务器绑定域名或 IP。
