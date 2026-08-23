# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

glm-chat：基于 Google ADK for Go（`google.golang.org/adk/v2`）的多用户网站聊天 agent。模型走智谱编码套餐的 OpenAI Responses 兼容端点，前端复用 ADK 自带 WebUI，外面自建一层用户名+密码登录，并用身份改写中间件保证多用户会话隔离。代码注释与用户可见文案均为中文。

## 常用命令

```bash
# 运行（ZAI_API_KEY 必填，否则启动即退出）
ZAI_API_KEY=xxx go run ./cmd/server

# 构建 / 测试 / 静态检查（无独立 lint 工具，用 go vet）
go build ./...
go test ./...
go vet ./...

# 运行单个包的测试
go test ./internal/auth/
```

环境变量：`ZAI_API_KEY`（必填）、`ZAI_BASE_URL`（默认 `https://open.bigmodel.cn/api/v1`）、`ZAI_MODEL`（默认 `glm-4.7`）、`PORT`（默认 8080）。

启动后入口是 `http://localhost:PORT/ui/`，未登录访问会被 302 到 `/login`。

## 架构

请求链路（cmd/server/main.go 装配）：

```
mux router
├── /login /register /logout          → auth.Handlers()（无需登录）
└── authed 子路由（middleware.Require）
    ├── /ui/                          → ADK 内嵌 WebUI（静态资源）
    └── /api/*                        → http.StripPrefix → middleware.EnforceIdentity → adkrest server
```

- **internal/app**：构建 llmagent。`AgentName`（`chat_agent`）同时用作 adkrest 的 appName——WebUI 通过 `/list-apps` 拿到这个名字，改名会导致前端找不到 agent。
- **internal/auth**：用户库（bcrypt 密码 + 7 天有效期的随机 hex token，存 SQLite）。登录页是内嵌的 HTML 模板，cookie 名 `glm_session`。
- **internal/middleware/auth.go**：`Require` 校验 cookie、把用户名注入 request context；`/api` 未登录返回 401 JSON，页面路径 302 到 `/login`。
- **internal/middleware/rewrite.go**：`EnforceIdentity` 是多用户隔离的核心。adkrest 的 user_id 由客户端传入（URL 路径段或 `/run`、`/run_sse` 请求体的 `userId` 字段），服务端必须全部改写为登录用户名，否则 A 可以冒充 B 访问他人会话。

### 关键约束

- **两个 SQLite 文件不能合并**：`data/sessions.db`（ADK 会话库，`dbsession.NewSessionService` 内部自行 gorm.Open）与 `data/users.db`（自建用户库）必须分开，共用一个文件会形成两条连接写同一库。
- **中间件顺序不可变**：`EnforceIdentity` 必须挂在 `Require` 之后（从 context 读用户名），且作用于已剥离 `/api` 前缀的路径（先 StripPrefix 再进中间件）。
- **EnforceIdentity 只改写请求、不碰响应**：`/run_sse` 依赖 SSE 流式 Flush，包一层响应 writer 可能破坏流式输出。
- **WebUI 挂载依赖接口断言**：`webui.NewLauncher().(addSubrouter)` 是对 ADK 内部类型的类型断言，升级 adk 版本时此处可能不兼容，需一并检查 `backendAddress` 参数（浏览器视角的 API 绝对地址）。
- 数据库文件（`data/*.db`）已被 gitignore，`data/` 目录在启动时自动创建。
