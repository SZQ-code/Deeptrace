# DeepTrace API 与运行控制

基础路径为 `http://127.0.0.1:8000/api/v1`，交互式 OpenAPI 文档位于 `/docs`。

## Provider 配置

默认 `fake` Provider 不需要外部凭据。真实模式使用：

- `DEEPTRACE_LLM_PROVIDER=deepseek`
- `DEEPTRACE_SEARCH_PROVIDER=tavily`
- `DEEPTRACE_DEEPSEEK_API_KEY` 与 `DEEPTRACE_TAVILY_API_KEY`

外部请求默认最多尝试三次；网络超时、`429` 和临时 `5xx` 会退避重试，认证、余额和参数错误不会重试。
Key 缺失不阻止 API 启动，但创建任务以及批准或恢复需要继续外部调用的任务时返回 `503`。
`GET /health` 只暴露 Provider 名称与 `ready`/`missing_credentials` 状态。

## 任务接口

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `POST` | `/research-tasks` | 创建自动或人工审批研究任务 |
| `GET` | `/research-tasks` | 读取任务历史 |
| `GET` | `/research-tasks/{id}` | 读取完整任务状态 |
| `POST` | `/research-tasks/{id}/approve` | 批准或替换研究计划 |
| `POST` | `/research-tasks/{id}/pause` | 在已持久化检查点暂停运行任务 |
| `POST` | `/research-tasks/{id}/resume` | 从检查点继续暂停任务 |
| `POST` | `/research-tasks/{id}/cancel` | 取消非终态任务 |
| `GET` | `/research-tasks/{id}/evidence` | 读取并筛选证据 |
| `GET` | `/research-tasks/{id}/report` | 读取最新报告 |
| `GET` | `/research-tasks/{id}/quality` | 读取质量指标 |
| `GET` | `/research-tasks/{id}/events/history` | 读取持久化事件历史 |
| `GET` | `/research-tasks/{id}/events` | 订阅可断线续传的 SSE 事件 |

## 创建任务

自动模式：

```powershell
$body = @{
  question = "DeepTrace 如何用证据链提高深度研究报告的可信度？"
  mode = "AUTO"
} | ConvertTo-Json

$task = Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/research-tasks" `
  -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

把 `mode` 改为 `REVIEW_PLAN` 后，任务会停在 `WAITING_APPROVAL`。批准计划：

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/research-tasks/$($task.id)/approve" `
  -ContentType "application/json" `
  -Body '{"approved":true}'
```

## SSE 事件契约

每条事件包含 `id`、`sequence`、`type`、`actor`、`summary`、`data` 和
`created_at`。客户端重连时发送 `Last-Event-ID`，服务端从 PostgreSQL 补发更大的事件序号，
终态任务补发完成后自动结束事件流。

## 恢复规则

- `CREATED`、`RUNNING`、`RETRYING`：API 启动时从最近安全检查点自动恢复。
- `WAITING_APPROVAL`：保持等待，用户批准后继续。
- `PAUSED`：保持暂停，只有显式调用 `resume` 才继续。
- `COMPLETED`、`PARTIAL`、`FAILED`、`CANCELLED`：终态，不自动重新执行。
