import type {
  HealthResponse,
  ResearchPlan,
  ResearchRequest,
  RunEvent,
  TaskDetail,
  TaskSummary,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as
      | { detail?: string }
      | null;
    throw new ApiError(payload?.detail ?? "请求未完成，请检查服务状态。", response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  tasks: () => request<TaskSummary[]>("/research-tasks"),
  task: (taskId: string) => request<TaskDetail>(`/research-tasks/${taskId}`),
  events: (taskId: string) =>
    request<RunEvent[]>(`/research-tasks/${taskId}/events/history`),
  createTask: (payload: ResearchRequest) =>
    request<TaskSummary>("/research-tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approve: (taskId: string, approved: boolean, plan?: ResearchPlan) =>
    request<{ task_id: string; accepted: boolean }>(
      `/research-tasks/${taskId}/approve`,
      {
        method: "POST",
        body: JSON.stringify({ approved, plan }),
      },
    ),
  pause: (taskId: string) =>
    request<TaskSummary>(`/research-tasks/${taskId}/pause`, { method: "POST" }),
  resume: (taskId: string) =>
    request<{ task_id: string; accepted: boolean }>(
      `/research-tasks/${taskId}/resume`,
      { method: "POST" },
    ),
  cancel: (taskId: string) =>
    request<TaskSummary>(`/research-tasks/${taskId}/cancel`, { method: "POST" }),
  eventStreamUrl: (taskId: string) => `${API_BASE}/research-tasks/${taskId}/events`,
};
