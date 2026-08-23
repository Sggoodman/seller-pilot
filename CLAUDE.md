# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

SellerPilot（卖家领航）：面向 Amazon 跨境电商的内部运营工作台 = 业务系统 + AI Agent + RAG 知识库 + 自动化。前后端分离：FastAPI 后端（`backend/`）+ Vue 3 前端（`frontend/`），PostgreSQL + pgvector 存储。代码注释与用户可见文案均为中文。

## 常用命令

```bash
# 数据库（开发期只起 PG 容器，映射宿主机 5433 避开本机 PostgreSQL）
# 工程 name=sellerpilot-dev，与全栈部署（工程名 glm-chat）的容器和卷完全隔离，两者可同时跑
docker compose up -d

# 后端（backend/ 目录下）
cd backend && uv sync
uv run python -m app.seed                        # 种子数据（可重复跑，清空重建）
uv run uvicorn app.main:app --port 8000          # 启动 API
uv run pytest                                    # 冒烟测试
uv run python scripts/smoke_api.py               # 17 项 API 全链路（需服务在跑）
uv run python scripts/smoke_agent.py             # SSE Agent 端到端（需 ZAI_API_KEY）
uv run python mcp_server.py                      # MCP Server（stdio）；--sse --port 9700 为 SSE

# 前端（frontend/ 目录下）
npm install && npm run dev                       # http://localhost:5173（vite 代理 /api → 8000）
npm run build

# 全栈容器化
docker compose -f docker-compose.prod.yml up -d --build
```

环境变量（`.env`，见 `.env.example`）：`ZAI_API_KEY`（必填，智谱编码套餐 key）、`ZAI_MODEL`（默认 glm-5.3）、`DATABASE_URL`（默认 localhost:5433）。

演示账号：`admin/admin123`（管理员）、`operator/op123456`（运营只读）。

## 架构与关键约束

```
backend/app/
├── api/          路由层（薄）：auth users products inventory orders dashboard chat kb alerts reports
├── services/     业务逻辑（inventory/orders/dashboard/alerts/reports/kb）
├── agent/
│   ├── llm.py    智谱 OpenAI Responses API 客户端 + fastembed 本地向量化
│   ├── loop.py   手写 tool-calling 循环 + SSE 事件生成器【核心】
│   └── tools/    registry.py（@tool 装饰器，签名+docstring → JSON Schema）+ definitions.py（6 工具）
├── core/         security.py（bcrypt/token/RBAC 依赖）、scheduler.py（预警定时扫描）
└── models.py     全部 ORM（11 张表；EMBEDDING_DIM=512 由 bge-small-zh 决定）
backend/mcp_server.py   MCP 入口，复用 agent/tools 注册表（mcp 2.0 SDK：MCPServer）
```

- **工具注册表是单一事实来源**：`app/agent/tools/registry.py` 的 `TOOLS` 同时驱动 Agent 的 function calling 与 MCP Server。改工具 = 改 `definitions.py` 一处，两边同步生效。工具必须是纯函数 + 自开 `SessionLocal`，不得依赖 FastAPI request。
- **智谱编码套餐网关只开放 OpenAI Responses API**（`/api/v1/responses`），`chat/completions` 会 403/格式错误；可用模型 `glm-5.3`、`glm-5-turbo`（`/models` 可查）。embedding 网关不提供，走本地 fastembed（`bge-small-zh-v1.5`，512 维，HF 镜像 + 禁 Xet，见 `llm.py`）。
- **SSE 事件协议**：`start/delta/tool_call/tool_result/done/error`（`loop.py` 的 `sse()`）。前端 `src/api/sse.js` 用 fetch 手动切帧（EventSource 不支持 POST+Header）。nginx 反代必须 `proxy_buffering off`（见 `frontend/nginx.conf`）。
- **SSE 路由的 DB 会话**：`api/chat.py` 先用请求级 session 做属主校验，流式生成器内用独立 `SessionLocal`（响应期间请求级 session 已关闭）。
- **越权防护**：chat/kb 一切按 id 访问必须校验 `user_id` 属主（不存在的会话与别人的会话同样返回 404）。
- **预警幂等**：`services/alerts.py` 扫描时跳过同产品已 open 的预警；安全库存口径 = 在库 + 在途 < 安全库存。
- **pgvector**：`init.sql`（挂容器 initdb.d）与 main.py lifespan 都会 `CREATE EXTENSION vector`，必须在 `create_all` 之前。
- **种子数据带剧本**：`seed.py` 里 GROWTH_SKU_INDEX（宠物饮水机近 30 天销量爬升）、DECLINE_SKU_INDEX（化妆镜滞销积压）、LOW_STOCK_INDEXES（7 个断货风险）是演示故事的锚点，调整需同步 README 演示脚本。
- **端口**：PG 宿主机 5433（本机 5432 已被占用），后端 8000，前端 5173/8080（容器）。
