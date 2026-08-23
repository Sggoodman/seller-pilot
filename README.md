# SellerPilot（卖家领航）

> Amazon 跨境电商企业的内部运营工作台：业务系统 + 数据看板 + AI Agent + RAG 知识库 + 自动化，一个人从 0 到 1 完成。

## 业务背景

一家 Amazon 跨境电商公司的运营团队每天面对三类效率问题：

1. **数据散落**：销量、订单、库存分布在不同后台，看个"今天卖得怎么样"要切五个页面；
2. **知识流失**：退货 SOP、补货流程、广告规范散落在聊天记录和老员工脑子里，新人上手慢、口径不统一；
3. **风险靠人盯**：哪个 SKU 快断货了要靠人工翻库存表，发现时往往已经晚了。

SellerPilot 把这三件事装进一个系统：**数据看板统一呈现、AI 助手对话式取数、知识库沉淀 SOP、库存预警自动扫描、AI 日报自动撰写**。

## 功能总览

| 模块 | 能力 |
|---|---|
| 数据看板 | 今日销售额/订单/退款、本月销售、低库存数 KPI，销售趋势折线、品类占比、Top10 产品 |
| 产品 / 库存 / 订单 | 完整 CRUD、多条件筛选分页；库存页低库存行标红、缺口计算 |
| **AI 运营助手** | 多会话管理、SSE 流式逐字输出；**工具调用过程可视化**（查库存→查销量→给结论全程可见）；回答全部基于实时数据 |
| **RAG 知识库** | txt/md/pdf 上传 → 自动分块向量化 → pgvector 语义检索；AI 助手直接引用 SOP 回答业务问题 |
| 预警中心 | 库存低于安全线自动预警（启动扫描 + 每 6 小时定时 + 手动触发），处理闭环 |
| AI 日报 | 一键汇总当日真实销售/库存/预警数据，LLM 撰写运营分析并存档 |
| 权限与安全 | admin/operator 双角色 RBAC，bcrypt 密码 + 可吊销 token，会话/文档属主隔离防越权 |

## 技术架构

```
Vue 3 + Element Plus + Pinia + ECharts        （前端 SPA）
        │  /api 反代（nginx / vite proxy，SSE 关闭缓冲）
        ▼
FastAPI ── 路由层（认证/校验）── 服务层（业务逻辑）
  │                                   ▲            ▲
  │                                   │            │
  ├─ Agent 循环（手写 tool-calling）───┘            │
  │     └─ 工具注册表（单一事实来源）───────────────┤
  │                                                │
  └─ MCP Server（stdio/SSE）── 同一份工具给外部客户端 ┘
        │
        ▼
PostgreSQL 16 + pgvector（业务表 + 向量检索，HNSW 索引）
        ▲
        │ OpenAI Responses API（智谱 GLM）
        │ fastembed / bge-small-zh-v1.5（本地向量化）
```

**为什么这样设计（面试可讲）：**

- **Agent 循环手写而非套框架**：核心就是「流式调用 → 捕获 function_call → 执行 → 回填 → 循环」约 200 行，透明可控、便于调试与讲述原理；工具异常不中断循环，作为 error 结果交还模型自行兜底。
- **工具注册表是单一事实来源**：工具 = 纯函数 + 自开 DB session + 类型注解签名。`@tool` 装饰器从签名 + docstring 生成 OpenAI JSON Schema，MCP Server 遍历同一注册表注册——**一份业务逻辑，同时服务自家 AI 助手与 Claude Desktop/Cursor 等通用 MCP 客户端**。
- **RAG 全链路自建**：滑窗分块（500 字/重叠 50）→ 本地 bge-small-zh 向量化（512 维，无 API 依赖）→ pgvector HNSW 余弦检索 → 命中片段作为工具结果喂给模型组织回答。
- **SSE 命名事件协议**：`start/delta/tool_call/tool_result/done/error` 六种事件，前端按事件渲染——正文逐字流出、工具面板实时插入，用户能"看见 AI 在查数"。
- **Token 而非 JWT 的取舍**：服务端可吊销（登出即失效），代价是每次查库——演示规模下值得，量大可换 Redis。

## 快速启动

### 方式一：Docker 一键启动（推荐演示）

```bash
cp .env.example .env          # 填入 ZAI_API_KEY
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend uv run python -m app.seed
# 打开 http://localhost:8080
```

### 方式二：本地开发

```bash
# 1. 起数据库（仅 PG 容器）
docker compose up -d

# 2. 后端
cd backend && uv sync
uv run python -m app.seed          # 首次灌种子数据（含演示账号/SOP）
uv run uvicorn app.main:app --port 8000

# 3. 前端
cd frontend && npm install && npm run dev
# 打开 http://localhost:5173
```

**演示账号**：`admin / admin123`（管理员）、`operator / op123456`（运营，只读）

### 演示脚本（5 分钟）

1. 登录 admin → 看板：KPI、趋势、品类占比（数据含周末高峰/爆品增长/滞销剧本）
2. AI 助手：「上周哪个站点卖得最好？有什么断货风险？」→ 观察工具调用面板实时查询 → 表格化结论
3. 继续问：「$65 的退货超 30 天了怎么处理？」→ AI 检索知识库 SOP 给出审批路径
4. 知识库页：检索测试「补货点怎么算」；上传自己的 md/pdf
5. 预警中心：立即扫描 → 7 条低库存；AI 日报：一键生成当日运营分析
6. 登出换 operator 登录：菜单少用户管理、写操作被拒（RBAC）

## MCP 接入（Claude Desktop / Cursor）

后端自带 MCP Server，与 AI 助手共用同一份工具：

```bash
cd backend && uv run mcp_server.py            # stdio 模式
uv run mcp_server.py --sse --port 9700        # SSE 模式（Cursor）
```

Claude Desktop `claude_desktop_config.json`：

```json
{
  "mcpServers": {
    "sellerpilot": {
      "command": "uv",
      "args": ["--directory", "G:/WorkSpace/glm-chat/backend", "run", "mcp_server.py"],
      "env": { "DATABASE_URL": "postgresql+psycopg://sellerpilot:sellerpilot@localhost:5433/sellerpilot" }
    }
  }
}
```

接入后可在 Claude Desktop 直接问「美国站有什么断货风险？」「退款审批权限是多少？」——AI 调用本项目工具查真实数据。

## 技术栈与 JD 能力映射

| JD 要求 | 项目落点 |
|---|---|
| Python 后端 | FastAPI + SQLAlchemy 2 + Pydantic v2，uv 管理依赖 |
| Vue 前端 | Vue 3 组合式 API + Element Plus + Pinia + ECharts |
| MySQL/PostgreSQL | PostgreSQL 表设计（11 张表、外键/索引/JSONB）、pgvector 向量检索 |
| 需求→库表→前后端→部署 | 全链路独立完成，含 docker-compose 全栈部署 |
| 大模型 API / AI Agent | 智谱 GLM（OpenAI Responses 兼容端点），手写流式 tool-calling 循环 |
| RAG | 分块/向量化/余弦检索全链路自建 |
| MCP | mcp 2.0 SDK，一份工具注册表双宿主复用 |
| 数据分析/自动化 | 看板聚合查询、库存预警定时扫描、AI 日报 |
| 权限与数据安全 | RBAC、bcrypt、可吊销 token、属主隔离 |
| 跨境电商业务 | SKU/ASIN/站点/FBA/安全库存/ACoS 等真实业务建模 |
| 从 0 到 1 | 本仓库完整提交历史，从清场到全栈一个分支可追溯 |

## 测试

```bash
cd backend && uv run pytest            # 5 项冒烟：RAG 分块/schema/密码/工具
uv run python scripts/smoke_api.py     # 17 项 API 全链路（需服务与种子数据）
uv run python scripts/smoke_agent.py   # SSE Agent 端到端（需 ZAI_API_KEY）
```

## 已知局限与演进方向（诚实声明）

- 单 uvicorn worker、无消息队列——演示规模足够，生产需多副本 + 任务队列（扫描/日报移入 worker）；
- 无 alembic 迁移——`create_all` 只适合演示，演进应引入迁移与 CI；
- 对话历史为固定滑窗（12 条）——可升级 token 计数或摘要压缩；
- MCP Server 直接读库，生产应加鉴权（token/OAuth）并按调用者过滤数据；
- 前端 chunk 偏大——可按需引入 Element Plus 组件与 ECharts 模块。
