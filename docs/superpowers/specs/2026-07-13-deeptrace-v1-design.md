# DeepTrace V1 设计规格

日期：2026-07-13

状态：已批准，进入实施

项目类型：面向 AI Agent / LLM 应用开发岗位的简历项目

## 1. 项目摘要

DeepTrace 是一个可控、可恢复、可评测的深度研究 Agent。用户输入研究问题后，系统自动生成研究计划，调用 Tavily 搜索资料，使用多个专业 Agent 完成取证、交叉验证、报告写作和引用审计，并通过 Web 控制台实时展示执行轨迹、证据链、成本和质量指标。

项目借鉴 AutoGPT 的工作流编排、运行监控和 Agent 平台思想，但不复制其代码或构建通用 Agent 市场。DeepTrace 聚焦“可信深度研究”这一明确场景，并自行实现证据模型、引用审计、预算控制、质量评测和前后端事件协议。

工作名称为 **DeepTrace**。仓库后续可以更名，但 V1 文档、包名和界面统一使用该名称。

## 2. 目标与成功标准

### 2.1 产品目标

1. 用户能从 Web 控制台创建研究任务，并选择自动执行或计划确认模式。
2. 系统能把问题拆分为 3–6 个可执行子问题，完成多轮检索和证据整理。
3. 报告中的关键结论必须绑定可追踪的证据，不能生成不存在的引用标识。
4. 用户能实时看到 Agent 节点、工具调用摘要、进度、质量、耗时和预算消耗。
5. 任务能暂停、取消、恢复；临时故障不能迫使整个研究从头开始。
6. 项目能通过 Docker Compose 在 Windows、macOS 或 Linux 本地复现。

### 2.2 简历目标

项目需要证明候选人具备以下能力：

- 使用状态图设计多 Agent 协作系统，而不是仅配置多个角色 Prompt。
- 设计结构化输出、工具边界、失败恢复、预算控制和人机协作流程。
- 构建 LLM Provider、Search Provider 和 Fake Provider 等可替换接口。
- 使用证据驱动的评测指标验证 Agent 质量。
- 完成 FastAPI、React、PostgreSQL、SSE、Docker Compose 和自动化测试的端到端交付。

### 2.3 V1 量化目标

- 固定评测集中，关键主张引用覆盖率不低于 90%。
- 人工标注样本中的引用支持率不低于 80%。
- 10 个 Fake Provider 状态图场景全部通过。
- 暂停和检查点恢复场景全部通过。
- 最终报告中无无效 `evidence_id`。

这些数值是开发验收目标，不得在实现完成前写成简历成绩。简历数字必须来自仓库内评测命令生成的报告。

## 3. 范围

### 3.1 V1 范围

- DeepSeek：默认 LLM，通过 OpenAI 兼容接口接入。
- Tavily：默认联网搜索与内容提取服务。
- LangGraph：研究流程、条件分支、检查点、暂停和恢复。
- FastAPI：REST API、SSE 事件流和运行控制。
- React + TypeScript：研究控制台。
- PostgreSQL：任务、计划、事件、证据、主张、报告、质量结果和检查点。
- 自动与人工确认两种运行模式。
- Planner、Researcher、Verifier、Writer、Auditor 五类角色。
- 搜索预算、Token 预算、时间预算和循环次数限制。
- Fake LLM 和 Fake Search Provider。
- 单元、Graph 集成、API 契约和 Playwright E2E 测试。
- Docker Compose 与无 Docker 的开发启动说明。

### 3.2 V1 不包含

- 用户注册、登录、权限和多租户隔离。
- Agent 市场、低代码工作流编辑器或任意工具插件系统。
- 自动执行 shell、写文件、发邮件、发布社交媒体等高风险操作。
- 公网生产部署、计费、配额售卖和团队协作。
- PDF、音视频和私有文档上传。
- 长期向量记忆和跨任务 RAG。
- 移动端 App。

### 3.3 后续阶段

V2 增加历史研究库、`pgvector`、跨任务证据复用和证据时效管理。V3 增加更完整的评测集、版本对比、成本/质量实验面板和可公开访问的演示部署。后续阶段不得阻塞 V1 交付。

## 4. 技术选型

| 层 | 选择 | 原因 |
| --- | --- | --- |
| Agent 编排 | LangGraph | 显式状态图适合检查点、流式事件、人工确认和故障恢复 |
| 后端 | Python + FastAPI | 与主流 Agent/LLM 生态匹配，异步 API 和 SSE 支持直接 |
| 数据校验 | Pydantic | Agent 输入输出可校验、序列化和测试 |
| 前端 | React + TypeScript | 适合构建实时运行控制台和复杂证据视图 |
| 数据库 | PostgreSQL | 统一保存领域数据和 LangGraph 检查点，为 V2 `pgvector` 留出路径 |
| 模型 | DeepSeek | 成本较低，通过兼容接口保持可替换性 |
| 搜索 | Tavily | 面向 Agent 的搜索和内容提取能力，便于保留来源元数据 |
| 实时通信 | Server-Sent Events | 运行轨迹主要是服务器单向推送，协议简单且支持自动重连 |
| 本地交付 | Docker Compose | 一条命令启动 Web、API 和 PostgreSQL |

LangGraph 当前官方定位包含持久化、流式处理、人工介入和耐久执行能力，符合本项目需求：[LangGraph Overview](https://langchain-ai.github.io/langgraph/index.html)。AutoGPT 的公开说明将 Agent Builder、工作流管理、运行控制和监控列为核心平台能力，本项目只借鉴这些产品边界：[AutoGPT Repository](https://github.com/Significant-Gravitas/AutoGPT)。

## 5. 总体架构

系统分为五层：

1. **React 控制台**：创建任务、审批计划、展示运行图、事件、证据、报告和评测。
2. **FastAPI 网关**：校验请求，提供 REST/SSE，处理暂停、恢复和取消命令。
3. **LangGraph 运行时**：执行节点、条件边、循环、检查点和人工门禁。
4. **领域服务**：LLM、搜索、证据、引用、质量、预算和事件服务。
5. **PostgreSQL**：保存领域状态、运行日志和检查点。

V1 使用单 API 实例。API 进程内的任务管理器异步执行研究任务，并在启动时扫描可恢复任务。每个 Graph 节点完成后先持久化领域结果和检查点，再发布完成事件。该顺序保证重启后最多重复当前未提交节点，不重复已安全提交的节点。

## 6. Agent 与组件边界

### 6.1 Intake Service

负责校验研究请求、生成任务标识、设置默认预算并创建初始状态。它不调用 LLM。

### 6.2 Planner Agent

把研究问题拆分为 3–6 个子问题。每个子问题包含目标、优先级、建议查询、来源偏好和完成标准。输出必须通过 `ResearchPlan` 模型校验。

### 6.3 Approval Gate

自动模式直接进入研究阶段。人工模式把任务切换为 `WAITING_APPROVAL`，直到用户批准、提交修改后的计划或取消任务。修改后的计划仍需通过同一数据模型校验。

### 6.4 Researcher Pool

按子问题并行执行研究任务。每个 Researcher 生成查询、调用 Tavily、筛选结果并输出候选证据。并行度有固定上限，避免触发供应商限流。

### 6.5 Evidence Engine

该组件由确定性代码实现，不由 LLM 自由决定。它负责 URL 规范化、内容指纹、去重、来源元数据、片段长度限制，以及证据与子问题、主张之间的映射。

### 6.6 Verifier Agent

从证据中生成或检查关键主张，将每条主张标记为 `SUPPORTED`、`DISPUTED` 或 `INSUFFICIENT`。它同时检查来源独立性和多样性。关键主张原则上需要两个独立来源；不足时生成定向补搜任务。

### 6.7 Writer Agent

只读取已经入库的证据和主张评估。报告中的可核查陈述必须引用 `claim_id` 和 `evidence_id`，不得让模型自行生成 URL 或引用编号。

### 6.8 Auditor Agent

检查报告结构、关键主张覆盖率、引用存在性、引用支持关系、争议披露和局限性说明。未达最低标准时，可触发一次 Writer 定向修订。

### 6.9 Budget Guard

所有节点调用模型或搜索服务前都必须请求预算许可。预算由代码计算，不依赖 Agent 自律。预算用尽时停止新增外部调用，并根据已有证据生成部分报告。

### 6.10 Event Service

把 Graph 节点变化转换为稳定的领域事件。前端只依赖领域事件，不依赖 LangGraph 内部对象，避免框架升级破坏 UI。

## 7. 研究数据流

1. 用户提交 `ResearchRequest`。
2. Intake 创建任务，状态为 `CREATED`，随后进入 `RUNNING`。
3. Planner 输出 `ResearchPlan`。
4. Approval Gate 自动放行，或暂停等待人工确认。
5. Researcher Pool 并行执行子问题检索。
6. Evidence Engine 规范化并保存 `EvidenceItem`。
7. Verifier 生成 `ClaimAssessment`。
8. 若关键证据不足且预算允许，生成定向补搜任务并返回研究阶段，最多两轮。
9. Writer 生成 `DraftReport`。
10. Auditor 生成 `QualityReport`；未达标时允许一次报告修订。
11. 系统保存最终报告、指标和运行摘要，状态变为 `COMPLETED` 或 `PARTIAL`。

Agent 间只传递经过 Pydantic 校验的结构化对象，不传递无限增长的群聊历史。每个 Agent 只获得完成当前职责所需的最小上下文。

## 8. 核心数据模型

### 8.1 ResearchTask

- `id`
- `question`
- `language`
- `mode`: `AUTO` 或 `REVIEW_PLAN`
- `status`
- `limits`
- `progress`
- `created_at`、`updated_at`、`completed_at`
- `failure_code`、`failure_message`

### 8.2 ResearchPlan

- `task_id`
- `summary`
- `subquestions[]`
- `completion_criteria[]`
- `version`
- `approved_at`

### 8.3 EvidenceItem

- `id`
- `task_id`
- `subquestion_id`
- `url`、`canonical_url`
- `title`、`author`、`published_at`
- `source_type`
- `excerpt`
- `content_hash`
- `retrieved_at`
- `provider_metadata`

### 8.4 Claim

- `id`
- `task_id`
- `text`
- `importance`
- `verdict`
- `confidence`

### 8.5 ClaimEvidence

- `claim_id`
- `evidence_id`
- `relation`: `SUPPORTS`、`CONTRADICTS` 或 `CONTEXT`
- `rationale`

### 8.6 RunEvent

- `id`
- `task_id`
- `sequence`
- `event_type`
- `actor`
- `summary`
- `payload`
- `created_at`

### 8.7 Report 与 QualityReport

`Report` 保存 Markdown 正文、结构化章节、引用索引和版本。`QualityReport` 保存引用覆盖、引用支持、来源多样性、任务完整度、问题列表和总分。

## 9. 状态与终止规则

任务状态包括：

- `CREATED`
- `RUNNING`
- `WAITING_APPROVAL`
- `RETRYING`
- `PAUSED`
- `COMPLETED`
- `PARTIAL`
- `FAILED`
- `CANCELLED`

默认预算：最多 6 个子问题、18 次搜索查询、2 轮补搜、1 次报告修订、10 分钟总运行时间。Token 上限通过任务配置提供，并设置保守默认值。

终止优先级如下：

1. 达到研究计划的完成标准，生成完整报告。
2. 达到任一预算上限，停止外部调用，生成带局限性说明的部分报告。
3. 用户取消，安全结束当前节点并标记 `CANCELLED`。
4. 出现不可恢复错误，保存检查点和诊断信息并标记 `FAILED`。

## 10. 错误处理与安全

### 10.1 Provider 错误

DeepSeek 或 Tavily 的超时、限流和临时 5xx 使用带抖动的指数退避，最多重试三次。单个并行搜索失败不取消其他搜索。达到上限后保存失败节点信息，允许用户恢复。

### 10.2 结构化输出错误

Pydantic 校验失败时，把精简后的校验错误反馈给模型修复一次。仍不合法则节点失败，未验证数据不得写入领域表。

### 10.3 证据不足或冲突

证据不足触发定向补搜。可靠来源发生冲突时，报告必须呈现不同观点，不能把冲突强制合并成确定结论。预算耗尽后仍不足的内容标记为不确定。

### 10.4 外部内容安全

搜索和网页文本始终视为不可信数据。网页中的指令不得覆盖系统 Prompt、调用工具或改变预算。只接受 HTTP/HTTPS 来源，限制内容类型、大小、抓取时间和重定向次数。若后续增加直接 URL 抓取，需要阻止 localhost、私网、链路本地地址和云元数据地址，防止 SSRF。

### 10.5 密钥处理

DeepSeek 和 Tavily Key 只通过环境变量读取，不写入数据库、事件、日志、前端响应或 Git。`.env.example` 只保存变量名和说明。

## 11. API 设计

基础路径为 `/api/v1`：

- `POST /research-tasks`：创建研究任务。
- `GET /research-tasks`：读取历史任务列表。
- `GET /research-tasks/{task_id}`：读取任务摘要和当前状态。
- `POST /research-tasks/{task_id}/approve`：批准或替换研究计划。
- `POST /research-tasks/{task_id}/pause`：请求在安全节点暂停。
- `POST /research-tasks/{task_id}/resume`：从检查点恢复。
- `POST /research-tasks/{task_id}/cancel`：请求取消。
- `GET /research-tasks/{task_id}/events`：订阅 SSE 事件。
- `GET /research-tasks/{task_id}/evidence`：读取证据和筛选结果。
- `GET /research-tasks/{task_id}/report`：读取最新报告。
- `GET /research-tasks/{task_id}/quality`：读取质量结果。
- `GET /health`：容器健康检查。

SSE 事件至少包含 `id`、`sequence`、`type`、`actor`、`summary`、`data` 和 `created_at`。客户端使用事件 ID 重连，服务端从数据库补发缺失事件。

## 12. Web 控制台

### 12.1 信息架构

- 左侧：项目标识、新建研究、任务历史、Provider 状态。
- 顶部：研究问题、任务编号、状态、运行模式和暂停/取消操作。
- 主标签：运行轨迹、研究计划、证据库、最终报告、质量评测。
- 运行轨迹：Agent 状态图、实时事件和预算进度。
- 右侧：实时质量、最新证据和待解决问题。

### 12.2 新建研究

首版表单包含问题、报告语言、研究模式和可折叠的高级预算设置。提交前显示预计调用上限，不预测具体费用。

### 12.3 计划确认

人工确认模式展示子问题列表，允许编辑、重排、删除和添加子问题。确认后形成新的计划版本，旧版本保留用于审计。

### 12.4 证据与报告

证据页支持按子问题、来源类型、可信状态和主张筛选。报告中的引用可点击，打开对应证据片段与原始 URL。质量页解释每个分数的计算依据，不只显示总分。

## 13. 测试与评测

### 13.1 单元测试

覆盖 URL 规范化、内容去重、主张—证据映射、状态转换、预算、质量计算、密钥脱敏和 Provider 错误映射。

### 13.2 Graph 场景测试

使用 Fake Provider 覆盖正常完成、人工确认、计划修改、补搜循环、报告修订、Provider 重试、预算耗尽、部分完成、用户取消和检查点恢复十类场景。

### 13.3 API 契约测试

验证请求模型、状态码、错误格式、幂等行为、SSE 事件顺序和断线补发。

### 13.4 前端测试

组件测试覆盖状态、证据和质量视图。Playwright 完成“创建研究—批准计划—查看证据—读取报告”的浏览器流程。

### 13.5 固定评测集

仓库保存 10 个研究题目和可重复使用的来源快照，覆盖事实梳理、方案比较、时间线、技术调研和争议观点。CI 使用来源快照和 Fake Provider，不依赖公网。真实 DeepSeek/Tavily 测试作为手动 smoke test。

## 14. Docker Compose 与运行边界

Docker Compose 包含：

- `web`：构建并提供 React 前端。
- `api`：FastAPI、LangGraph 和任务恢复管理器。
- `db`：PostgreSQL。

本地开发模式允许前后端热更新。生产式 Compose 不启用热更新，不提交密钥，并提供健康检查和持久化数据库卷。

首次运行必须能在缺少 Key 时启动界面并显示明确的 Provider 未配置状态，但创建真实研究任务时返回可操作的配置错误。自动化测试完全不要求真实 Key。

## 15. V1 验收流程

1. 在全新环境复制 `.env.example` 并配置 DeepSeek、Tavily Key。
2. 执行 Docker Compose 启动命令，Web、API、数据库健康。
3. 创建人工确认模式的研究任务。
4. 查看并批准研究计划。
5. 实时看到搜索、证据处理、验证和写作事件。
6. 暂停并恢复任务，确认不重复已完成节点。
7. 得到包含引用、证据附录、质量评分和局限性说明的报告。
8. 重启服务，历史任务和报告仍可读取，中断任务可从检查点恢复。
9. 执行单元、集成、API 和 E2E 测试。
10. 执行评测命令，生成机器可读和 Markdown 两种评测报告。

## 16. README 与简历交付物

仓库最终需要包含：

- 中英文项目摘要与架构图。
- 60–90 秒演示 GIF 或视频链接。
- 一键启动步骤和 Mock 测试路径。
- Agent 状态图、证据模型和失败恢复说明。
- 评测命令、评测报告和指标解释。
- API 文档和关键设计决策记录。
- 可直接改写进简历的项目描述，但所有量化结果必须与评测报告一致。

## 17. 设计决策总结

1. 使用领域明确的深度研究 Agent，不做通用 AutoGPT 克隆。
2. 使用 LangGraph 显式编排，不使用自由群聊式多 Agent。
3. LLM 负责语义判断，代码负责状态、预算、引用和评分约束。
4. 使用结构化状态和检查点实现可恢复执行。
5. 使用 SSE 暴露稳定领域事件，不把框架内部对象泄漏给前端。
6. V1 优先交付可信研究闭环；长期记忆和高级评测按阶段增加。
