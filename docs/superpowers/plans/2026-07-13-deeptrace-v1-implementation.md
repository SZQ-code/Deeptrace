# DeepTrace V1 实施计划

日期：2026-07-13

状态：已完成

依据：[DeepTrace V1 设计规格](../specs/2026-07-13-deeptrace-v1-design.md)

## 实施原则

1. 采用垂直切片，每个阶段都留下可运行、可测试的结果。
2. CI 和默认开发路径不依赖真实 DeepSeek/Tavily Key。
3. Agent 之间只传递 Pydantic 结构，不共享无限增长的聊天历史。
4. LLM 负责语义工作，代码负责状态、预算、引用映射和质量约束。
5. 所有外部 Provider 都通过接口接入，Fake Provider 与真实 Provider 使用相同契约。
6. 未经评测的目标数字不写成项目成绩。

## 仓库结构

```text
Deeptrace/
├─ backend/
│  ├─ pyproject.toml
│  ├─ src/deeptrace/
│  │  ├─ api/
│  │  ├─ core/
│  │  ├─ domain/
│  │  ├─ graph/
│  │  ├─ providers/
│  │  └─ services/
│  └─ tests/
├─ frontend/
│  ├─ src/
│  └─ package.json
├─ docs/
├─ .env.example
├─ compose.yaml
└─ README.md
```

## 阶段 1：领域契约与 Fake Provider

### 交付内容

- Python 包、格式化、静态检查和 Pytest 配置。
- `ResearchTask`、`ResearchPlan`、`EvidenceItem`、`Claim`、`ClaimEvidence`、`RunEvent`、`Report`、`QualityReport`。
- 任务状态、运行模式、主张判定、证据关系等枚举。
- `LLMProvider` 与 `SearchProvider` 协议。
- 可脚本化的 Fake Provider，用固定响应模拟成功、超时、限流和非法结构。
- FastAPI `/api/v1/health`。

### 验证

- 模型拒绝非法状态、非法 URL 和无效预算。
- Fake Provider 调用可计数、可重复、可注入故障。
- 后端测试与静态检查通过。

## 阶段 2：LangGraph 研究闭环

### 交付内容

- `ResearchState` 与节点输入输出。
- Intake、Planner、Approval Gate、Researcher、Verifier、Writer、Auditor 节点。
- 补搜最多 2 轮、报告修订最多 1 次。
- 搜索、时间、Token 和子问题预算护栏。
- 领域事件转换器，隐藏 LangGraph 内部事件。

### 验证

- 使用 Fake Provider 覆盖正常完成、人工确认、补搜、修订、预算耗尽和取消。
- 状态图不存在无限循环；达到预算时产生 `PARTIAL` 结果。
- 报告中的引用全部能解析到已存在的 `evidence_id`。

## 阶段 3：API、PostgreSQL 与恢复

### 交付内容

- 任务创建、列表、详情、审批、暂停、恢复、取消 API。
- PostgreSQL 领域表与迁移。
- LangGraph PostgreSQL Checkpointer。
- SSE 事件流，支持 `Last-Event-ID` 断线补发。
- 应用启动时扫描并恢复安全状态的未完成任务。

### 验证

- API 契约测试覆盖成功与错误响应。
- 重启服务后历史任务可读取，中断任务可从最近检查点继续。
- 事件序列严格递增，重连后不丢失已持久化事件。

## 阶段 4：React 研究控制台

### 交付内容

- 新建研究表单与预算高级设置。
- 研究任务列表、状态筛选和 Provider 配置状态。
- Agent 运行图、实时事件、预算进度、暂停与取消。
- 计划审批和计划版本展示。
- 证据库、主张—证据关系、报告和质量评测页面。

### 验证

- TypeScript 构建、组件测试通过。
- SSE 断线重连不会重复渲染事件。
- Playwright 通过创建—审批—证据—报告完整流程。

## 阶段 5：DeepSeek、Tavily 与引用审计

### 交付内容

- OpenAI 兼容 DeepSeek Provider。
- Tavily 搜索 Provider。
- Provider 超时、限流和 5xx 的指数退避。
- URL 规范化、内容指纹、来源去重和内容长度限制。
- Claim–Evidence 映射、引用存在性、支持关系和冲突披露检查。

### 验证

- 缺少 Key 时应用可启动，真实任务返回可操作的配置错误。
- Key 不进入日志、事件、数据库和前端响应。
- 手动 smoke test 生成可点击引用的完整报告。

## 阶段 6：评测与发布交付

### 交付内容

- 10 个固定研究题目与来源快照。
- 引用覆盖率、支持率、来源多样性和任务完整度指标。
- Markdown 与 JSON 评测报告。
- Docker Compose：`web`、`api`、`db`。
- 中英文 README、架构图、演示脚本和简历数据更新说明。

### 验证

- `docker compose up --build` 后三个服务健康。
- 后端测试、前端测试、E2E、构建和评测命令全部通过。
- 全新环境按 README 能完成 Fake Provider 演示。
- 真实评测结果满足或如实记录设计规格中的目标。

## 提交策略

- 每个阶段至少一个独立提交。
- 提交前运行当前阶段全部验证命令。
- 不提交 API Key、Word 简历文档、数据库卷、缓存或生成报告中的敏感数据。
- 不把尚未实现的后续阶段描述为已完成。
