# DeepTrace

DeepTrace 是一个可控、可恢复、证据驱动的深度研究 Agent。系统使用显式工作流状态、
有界工具调用、主张—证据映射和可量化质量检查，避免不可控的无限 Agent 循环。

## 当前进度

V1 阶段 1–4 已完成：

- Pydantic 严格领域模型与可替换 Provider 协议。
- Planner、Researcher、Verifier、Writer、Auditor 五角色 LangGraph 工作流。
- 自动执行与人工审批模式，暂停、恢复、取消和启动恢复。
- FastAPI REST API、可按 `Last-Event-ID` 补发的 SSE 事件流。
- PostgreSQL 领域快照、追加式事件、LangGraph Checkpointer 和 Alembic 迁移。
- 无 Key 的确定性 Demo Provider；单元、Graph、API 和 PostgreSQL 恢复测试。
- React + TypeScript 研究取证台，支持任务列表、计划审批、实时轨迹、证据库、报告和质量审计。
- SSE 增量事件合并、断线状态提示、桌面/移动端响应式布局与 Playwright 端到端测试。

下一阶段接入 DeepSeek 与 Tavily，并补强真实网页引用审计。

## Windows 本地启动

```powershell
cd D:\Goodcodes\Deeptrace
Copy-Item .env.example .env
docker compose up -d --wait db

cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
.\.venv\Scripts\python.exe -m deeptrace.main
```

另开一个 PowerShell 窗口启动前端：

```powershell
cd D:\Goodcodes\Deeptrace\frontend
npm install
npm run dev
```

访问：

- 研究控制台：`http://127.0.0.1:5174`
- API 健康检查：`http://127.0.0.1:8000/api/v1/health`
- Swagger UI：`http://127.0.0.1:8000/docs`

Windows 请使用 `python -m deeptrace.main`，入口会为异步 psycopg 配置兼容的 Selector
事件循环。默认 Demo 路径不需要 DeepSeek 或 Tavily Key。

如只想运行无数据库开发模式：

```powershell
$env:DEEPTRACE_DATABASE_BACKEND = "memory"
.\.venv\Scripts\python.exe -m deeptrace.main
```

## 质量检查

```powershell
cd D:\Goodcodes\Deeptrace\backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy src
```

前端检查：

```powershell
cd D:\Goodcodes\Deeptrace\frontend
npm test
npm run test:e2e
npm run build
```

运行真实 PostgreSQL 专项测试：

```powershell
$env:DEEPTRACE_TEST_DATABASE_URL = "postgresql://deeptrace:deeptrace@127.0.0.1:55432/deeptrace"
.\.venv\Scripts\python.exe -m pytest tests/test_postgres_persistence.py -v
```

## 文档

- [API 与运行控制](docs/API.md)
- [V1 设计规格](docs/superpowers/specs/2026-07-13-deeptrace-v1-design.md)
- [实施计划](docs/superpowers/plans/2026-07-13-deeptrace-v1-implementation.md)
