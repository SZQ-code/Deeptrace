# DeepTrace V1 架构

## 1. 目标与边界

DeepTrace 把“生成一篇答案”拆成可观察、可恢复、可评测的研究流水线。LLM 负责规划、语义判断和写作；确定性代码负责状态、预算、证据 ID、引用映射、质量计算和错误边界。

V1 使用单 API 实例与单用户本地数据库。它不是通用 AutoGPT 克隆，也不执行任意 Shell 或外部副作用工具。

## 2. 系统拓扑

```mermaid
flowchart TB
    Browser["React / TypeScript 控制台"]
    Nginx["Nginx 静态站点 + /api 反向代理"]
    API["FastAPI REST + SSE"]
    Runner["ResearchTaskRunner"]
    Graph["LangGraph 有界状态图"]
    Providers["DeepSeek + Tavily / Fake Providers"]
    Domain["Evidence / Citation / Quality Services"]
    Postgres[("PostgreSQL 17")]
    Checkpoints[("LangGraph Checkpoints")]

    Browser <--> Nginx
    Nginx <--> API
    API --> Runner
    Runner --> Graph
    Graph <--> Providers
    Graph <--> Domain
    Runner <--> Postgres
    Graph <--> Checkpoints
    Checkpoints --- Postgres
    Runner -. "SSE domain events" .-> API
```

Docker Compose 使用健康依赖顺序启动：`db` 健康 → `api` 执行 Alembic 后健康 → `web` 启动。`web` 关闭代理缓冲以持续转发 SSE。

## 3. Agent 状态图

```mermaid
flowchart LR
    Start(("Start")) --> Intake
    Intake --> Planner
    Planner --> Gate{"Review plan?"}
    Gate -->|"manual"| Approval["Approval Gate"]
    Approval -->|"approved"| Researcher
    Approval -->|"rejected"| Cancelled(("Cancelled"))
    Gate -->|"auto"| Researcher
    Researcher --> Evidence["Evidence Engine"]
    Evidence --> Verifier
    Verifier --> NeedMore{"Insufficient + budget?"}
    NeedMore -->|"yes, max 2 rounds"| Researcher
    NeedMore -->|"no"| Writer
    Writer --> Auditor
    Auditor --> Revise{"Score < 80 + revision budget?"}
    Revise -->|"yes, max 1"| Writer
    Revise -->|"no"| Finalize
    Finalize --> Done(("Completed / Partial"))
```

每个 Agent 只接收完成职责所需的 Pydantic 结构，不共享无限增长的聊天历史。补搜与修订边都受硬预算控制，因此状态图不会无限循环。

## 4. 数据流与一致性

```mermaid
sequenceDiagram
    actor User
    participant Web
    participant API
    participant Runner
    participant Graph
    participant Provider
    participant DB as PostgreSQL

    User->>Web: 提交 ResearchRequest
    Web->>API: POST /research-tasks
    API->>DB: 保存 CREATED 任务
    API->>Runner: 启动异步执行
    Runner->>Graph: 创建或恢复 thread_id
    Graph->>Provider: 结构化 LLM / Search 调用
    Provider-->>Graph: ResearchPlan / SearchResult / Draft
    Graph->>DB: 保存证据、主张、报告、质量与 checkpoint
    Graph->>DB: 追加领域事件
    DB-->>API: 按 sequence 读取事件
    API-->>Web: SSE（支持 Last-Event-ID 补发）
    Web-->>User: 轨迹、证据、报告与质量指标
```

关键顺序是“先持久化节点结果和 checkpoint，再发布完成事件”。服务重启后，Runner 扫描可恢复状态并使用同一个 `thread_id` 继续执行。

## 5. 证据与引用约束

1. Search Provider 只产生候选 `SearchResult`。
2. Evidence Engine 规范化 URL、清除追踪参数、计算内容 SHA-256、去重并生成稳定 UUID。
3. Verifier 只能把 Claim 连接到已入库 `evidence_id`。
4. Writer 只提交 Claim/Evidence ID，不自行生成 URL。
5. Citation Renderer 从证据库确定性追加可点击来源。
6. Auditor 检查未知 ID、孤立引用、支持关系、来源多样性和冲突披露。

质量总分权重为：引用覆盖 35%、引用支持 30%、来源多样性 15%、任务完整度 20%。未知引用会触发硬性降分；关键主张覆盖低于 90% 或支持率低于 80% 会记录问题。

## 6. Provider 与失败处理

- `LLMProvider` 和 `SearchProvider` 是供应商无关协议，Fake 与真实 Provider 共用契约。
- DeepSeek 通过 JSON Output 返回结构化候选，再由 Pydantic 本地校验。
- Tavily 结果在进入图状态前统一规范化。
- 超时、429 和临时 5xx 采用带退避的有限重试；单个并行搜索失败不取消其他搜索。
- Key 只从环境变量读取，不进入日志、事件、数据库或响应。

## 7. 评测边界

固定评测集包含 10 题、20 条短来源快照。运行时替换外部 Provider，但仍执行完整状态图，适合 CI 回归证据 ID、引用链接、审计规则与指标计算。

离线快照分数不等于模型准确率。真实 DeepSeek/Tavily 的时效性、检索召回和生成质量只能通过带 Key 的独立 smoke test 或人工标注评测得出。
