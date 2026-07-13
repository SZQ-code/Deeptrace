# DeepTrace V1 90 秒演示脚本

## 演示前准备

```powershell
cd D:\Goodcodes\Deeptrace
docker compose up --build -d --wait
docker compose ps
```

确认 `web`、`api`、`db` 都是 `healthy`，然后打开 <http://127.0.0.1:5174>。

## 0–15 秒：项目定位

讲解：

> DeepTrace 是一个可恢复、证据驱动的深度研究 Agent。与只调用一次大模型不同，它用 LangGraph 显式编排 Planner、Researcher、Verifier、Writer 和 Auditor，并把证据与引用约束交给确定性代码。

画面：展示左侧任务列表、顶部 Provider 状态和中间 Agent 运行图。

## 15–35 秒：创建人工审批任务

1. 点击“新建研究”。
2. 输入：“比较 LangGraph 与 CrewAI 在持久化和故障恢复方面的设计”。
3. 选择“计划确认”模式并提交。
4. 展示 Planner 生成的子问题和完成标准，点击批准。

讲解：

> 人工门控使用同一个结构化 ResearchPlan；用户修改后仍需通过 Pydantic 校验，避免把自由文本直接写入状态图。

## 35–60 秒：轨迹与证据链

1. 切换“运行轨迹”，指出 Researcher、Verifier、Writer、Auditor 节点。
2. 展示 SSE 实时事件和搜索预算。
3. 打开“证据库”，展示来源类型、片段、规范化 URL 和证据 ID。

讲解：

> 搜索结果不会直接进入报告。Evidence Engine 先做 URL 规范化、内容指纹和去重；Verifier 再建立 Claim–Evidence 支持关系。

## 60–80 秒：报告与质量审计

1. 打开“最终报告”，点击一条引用。
2. 切换“质量评测”，展示引用覆盖、支持、来源多样性和任务完整度。

讲解：

> Writer 只引用已入库的 ID，最终链接由代码渲染。Auditor 会拒绝未知 ID、孤立引用和未披露冲突，而不是只给一个不可解释的总分。

## 80–90 秒：恢复与量化结果

讲解：

> 任务、事件和 LangGraph checkpoint 都保存在 PostgreSQL，API 重启后可读取历史并恢复未完成任务。固定 10 题离线快照评测目前 10/10 通过，四项证据指标均为 100%；该数字只代表确定性证据管线，不冒充真实模型准确率。

画面：打开 [离线评测报告](../reports/evaluation/deeptrace-v1-offline.md) 的指标表。

## 备用故障演示

如果现场网络或 Key 不可用，保持 Fake Provider。它与真实 Provider 使用相同接口，能够稳定演示完整状态图。不要在演示中临时切换真实 Key，也不要展示 `.env` 文件。
