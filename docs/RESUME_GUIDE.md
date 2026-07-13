# DeepTrace V1 简历写法

## 项目名称与技术栈

**DeepTrace｜可恢复、证据驱动的深度研究 Agent**

**技术栈：** Python、LangGraph、Pydantic、FastAPI、SSE、PostgreSQL、Alembic、React、TypeScript、DeepSeek API、Tavily Search、Pytest、Vitest、Playwright、Docker Compose、Nginx

## 推荐完整版（4 条）

- 基于 LangGraph 设计 Planner、Researcher、Verifier、Writer、Auditor 五角色有界状态图，使用 Pydantic 结构化契约和搜索/Token/时间/循环预算，支持自动执行与人工审批，避免自由对话式 Agent 的不可控循环。
- 自研 Evidence Engine 与 Claim–Evidence 数据模型，完成 URL 规范化、SHA-256 内容去重、稳定证据 ID、来源分类和确定性可点击引用；Auditor 检查未知引用、支持关系、来源多样性与冲突披露。
- 使用 FastAPI + SSE 构建任务控制与增量事件协议，结合 PostgreSQL、Alembic 和 LangGraph Checkpointer 持久化任务、事件及图状态，实现暂停/恢复/取消、`Last-Event-ID` 断线补发和服务启动恢复。
- 抽象 DeepSeek/Tavily/Fake Provider 统一接口，对超时、429、临时 5xx 实现有界退避；构建 React/TypeScript 控制台与 web/api/db 三服务 Docker Compose，并以 10 题离线快照评测验证证据管线 10/10 通过，四项指标均为 100%。

## 一页简历精简版（3 条）

- 使用 LangGraph + Pydantic 构建五角色深度研究状态图，支持人工审批、预算守卫、补搜/修订上限和 PostgreSQL checkpoint 恢复。
- 设计 Evidence Engine 与 Claim–Evidence 引用审计，保证报告引用均可解析到已入库证据，并检测支持关系、来源多样性和证据冲突。
- 基于 FastAPI/SSE + React/TypeScript + PostgreSQL 完成端到端研究控制台，以 Docker Compose 一键交付；10 题离线证据回归 10/10 通过，四项证据指标 100%。

## ATS 技术栈行

`Python / LangGraph / Pydantic / FastAPI / SSE / PostgreSQL / React / TypeScript / DeepSeek API / Tavily / Docker Compose / Pytest / Playwright`

如果版面紧张，优先保留 LangGraph、FastAPI、PostgreSQL、React/TypeScript、DeepSeek、Tavily 和 Docker Compose。

## 数字使用规则

可以写：

- `5` 类 Agent 角色。
- `10` 个固定评测题目、`20` 条来源快照。
- 离线回归 `10/10` 通过。
- 引用覆盖率、引用支持率、来源多样性、任务完整度均为 `100%`。
- Docker Compose `3` 个健康服务。
- 自动化验收通过 `38` 项 Pytest、`4` 项 Vitest 和 `1` 项 Playwright E2E。

必须加限定：这些评测数字来自 `offline_snapshot`，证明固定快照上的证据和引用管线。不要写成“DeepSeek 准确率 100%”“真实搜索召回率 100%”或“生产可用率 100%”。

## 三分钟面试讲法

1. **问题：** 普通研究 Agent 容易无限循环、伪造引用、重启丢进度且结果难评测。
2. **编排：** 用 LangGraph 显式状态和条件边组织五类角色，用代码而不是 Prompt 控制预算与循环。
3. **可信性：** SearchResult 先进入 Evidence Engine；Writer 只能引用已入库 ID；Auditor 再执行可解释检查。
4. **工程化：** FastAPI/SSE 负责控制与实时事件，PostgreSQL 保存领域状态和 checkpoint，React 展示轨迹、证据与质量。
5. **供应商边界：** DeepSeek、Tavily 和 Fake Provider 使用同一协议，错误统一映射、密钥只从环境变量读取。
6. **验证：** 讲离线评测边界、自动化测试、三服务容器健康，以及一次 API 重启后仍能读取任务的实际验证。

## 面试常见追问

### 为什么不用一次 Prompt 完成？

单次调用无法提供节点级预算、人工门控、增量事件、检查点恢复和结构化审计。状态图使每一步的输入、输出和失败边界可观测。

### LangGraph 提供了什么，你自己实现了什么？

LangGraph 提供状态图执行与 checkpoint 接口；Evidence Engine、Claim–Evidence 模型、引用渲染、质量公式、Provider 错误映射、SSE 领域事件和恢复策略是项目代码实现。

### 100% 是否过于理想？

这是故意确定化的离线回归集，用来发现引用管线退化。它不评价实时检索或模型推理；真实 Provider 需要扩大人工标注集并报告置信区间、失败样本和成本。

### 为什么用 SSE 而不是 WebSocket？

V1 的主要通信是服务器向浏览器单向推送运行事件；SSE 协议简单、浏览器原生重连，并能使用 `Last-Event-ID` 补发持久化事件。
