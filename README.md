# DeepTrace

[English](README.en.md) · [架构](docs/ARCHITECTURE.md) · [API](docs/API.md) · [评测报告](reports/evaluation/deeptrace-v1-offline.md) · [演示脚本](docs/DEMO_SCRIPT.md)

DeepTrace 是一个可控、可恢复、证据驱动的深度研究 Agent。它把 Planner、Researcher、Verifier、Writer、Auditor 组织为有界 LangGraph 状态图，并用确定性代码约束预算、证据入库、Claim–Evidence 映射和引用审计。

项目面向 AI Agent / LLM 应用开发岗位，重点展示的不只是“调用模型”，而是完整的 Agent 工程闭环：结构化契约、工具边界、人工审批、失败恢复、实时事件、质量评测和可复现交付。

## V1 能力

- LangGraph 显式编排五类 Agent，限制补搜、报告修订、搜索、Token 和运行时间预算。
- 自动执行与人工审批两种模式；支持暂停、恢复、取消和服务重启恢复。
- DeepSeek JSON Output 与 Tavily Search 可替换 Provider；无 Key 时默认使用确定性 Fake Provider。
- Evidence Engine 负责 URL 规范化、内容指纹、去重、来源分类与稳定证据 ID。
- Auditor 检查引用存在性、Claim–Evidence 支持关系、来源多样性和冲突披露。
- FastAPI REST/SSE、PostgreSQL 领域状态与 LangGraph Checkpointer、React/TypeScript 研究控制台。
- 10 题离线来源快照评测，输出 JSON/Markdown；默认运行不访问公网、不消耗 API Key。
- Docker Compose 一键启动 `web`、`api`、`db`，包含迁移、健康检查与依赖顺序。

## 技术栈

| 层次 | 技术 |
| --- | --- |
| Agent 编排 | Python 3.12、LangGraph、Pydantic |
| LLM / 搜索 | DeepSeek API、Tavily Search、Fake Provider |
| API / 实时通信 | FastAPI、REST、SSE、Uvicorn |
| 数据 / 恢复 | PostgreSQL 17、Alembic、LangGraph PostgreSQL Checkpointer |
| 前端 | React 19、TypeScript、Vite、响应式 CSS |
| 测试 / 交付 | Pytest、Vitest、Playwright、Ruff、Mypy、Docker Compose、Nginx |

## 一键运行（推荐）

默认 Fake Provider 不需要 `.env` 或 API Key：

```powershell
cd D:\Goodcodes\Deeptrace
docker compose up --build -d --wait
docker compose ps
```

打开：

- 研究控制台：<http://127.0.0.1:5174>
- API 健康检查：<http://127.0.0.1:8000/api/v1/health>
- Swagger UI：<http://127.0.0.1:8000/docs>

停止服务但保留 PostgreSQL 数据：

```powershell
docker compose down
```

## 切换到 DeepSeek + Tavily

复制配置并填写 Key：

```powershell
Copy-Item .env.example .env
```

```dotenv
DEEPTRACE_LLM_PROVIDER=deepseek
DEEPTRACE_SEARCH_PROVIDER=tavily
DEEPTRACE_DEEPSEEK_API_KEY=your-deepseek-key
DEEPTRACE_TAVILY_API_KEY=your-tavily-key
```

重建 API：

```powershell
docker compose up --build -d --wait api web
```

Key 缺失时 API 仍可启动，`/health` 会显示 `missing_credentials`，创建真实任务会返回不含密钥内容的 `503` 操作提示。密钥不会进入任务、事件、数据库或前端响应。

## 离线评测

评测集固定 10 个题目和 20 条来源快照，每题执行完整 Planner → Researcher → Verifier → Writer → Auditor 状态图：

```powershell
cd D:\Goodcodes\Deeptrace\backend
.\.venv\Scripts\python.exe -m deeptrace.evaluation --output-dir ..\reports\evaluation
```

当前 `v1` 快照回归结果：10/10 通过；引用覆盖率、引用支持率、来源多样性、任务完整度均为 100%。这些数字验证的是仓库内固定快照上的证据与引用管线，不代表 DeepSeek/Tavily 的实时质量或模型准确率。

V1 最终验收同时通过 38 项 Pytest、4 项 Vitest 和 1 项 Playwright 浏览器 E2E。

## 本地开发与质量检查

后端：

```powershell
cd D:\Goodcodes\Deeptrace\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src
```

前端：

```powershell
cd D:\Goodcodes\Deeptrace\frontend
npm install
npm test
npm run build
npm run test:e2e
```

## 核心设计

```mermaid
flowchart LR
    U["用户 / React 控制台"] --> A["FastAPI REST + SSE"]
    A --> G["LangGraph 运行时"]
    G --> P["Planner"]
    P --> R["Researcher"]
    R --> E["Evidence Engine"]
    E --> V["Verifier"]
    V --> W["Writer"]
    W --> Q["Auditor"]
    Q --> A
    G <--> D[("PostgreSQL + Checkpoints")]
    R --> T["Tavily / Fake Search"]
    P --> L["DeepSeek / Fake LLM"]
    V --> L
    W --> L
```

更多说明见 [架构文档](docs/ARCHITECTURE.md)、[简历写法](docs/RESUME_GUIDE.md) 和 [V1 设计规格](docs/superpowers/specs/2026-07-13-deeptrace-v1-design.md)。

## 设计依据

- Docker Compose 通过 `healthcheck` 与 `service_healthy` 等待依赖真正可用：[Docker startup order](https://docs.docker.com/compose/how-tos/startup-order/)
- SSE 使用浏览器原生 `EventSource` 接收服务器单向事件流：[MDN Server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- DeepSeek 使用 JSON Output 接口并在本地继续执行 Pydantic 校验：[DeepSeek Chat Completion](https://api-docs.deepseek.com/api/create-chat-completion)
- Tavily 搜索结果经过本地 Evidence Engine 规范化，不直接成为报告引用：[Tavily Search API](https://docs.tavily.com/documentation/api-reference/endpoint/search)

## V1 边界

V1 是单用户、本地演示系统，不包含登录、多租户、公开云部署、通用工具市场、任意 Shell 执行、长记忆或跨任务 RAG。真实 Provider 评测因当前未配置 Key，不宣称已经完成。
