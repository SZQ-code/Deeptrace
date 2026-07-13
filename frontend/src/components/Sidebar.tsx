import { CirclePlus, FlaskConical, Search, Sparkles } from "lucide-react";
import { useMemo, useState } from "react";

import type { HealthResponse, TaskStatus, TaskSummary } from "../types";
import { StatusBadge } from "./StatusBadge";

interface SidebarProps {
  tasks: TaskSummary[];
  selectedTaskId: string | null;
  health: HealthResponse | null;
  onSelect: (taskId: string) => void;
  onCreate: () => void;
}

export function Sidebar({ tasks, selectedTaskId, health, onSelect, onCreate }: SidebarProps) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<TaskStatus | "ALL">("ALL");
  const filtered = useMemo(
    () =>
      tasks.filter(
        (task) =>
          (status === "ALL" || task.status === status) &&
          task.question.toLowerCase().includes(query.toLowerCase()),
      ),
    [query, status, tasks],
  );

  return (
    <aside className="sidebar">
      <div className="brand-lockup">
        <div className="brand-mark" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
        <div>
          <strong>DeepTrace</strong>
          <small>RESEARCH LEDGER</small>
        </div>
      </div>

      <button className="primary-action" type="button" onClick={onCreate}>
        <CirclePlus size={18} />
        新建研究
        <span>⌘ N</span>
      </button>

      <div className="sidebar-section task-browser">
        <div className="section-label-row">
          <span className="section-label">研究记录</span>
          <span className="count-label">{tasks.length}</span>
        </div>
        <label className="search-field">
          <Search size={14} aria-hidden="true" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索问题"
            aria-label="搜索研究问题"
          />
        </label>
        <select
          className="status-filter"
          value={status}
          onChange={(event) => setStatus(event.target.value as TaskStatus | "ALL")}
          aria-label="按状态筛选"
        >
          <option value="ALL">全部状态</option>
          <option value="RUNNING">研究中</option>
          <option value="WAITING_APPROVAL">待确认</option>
          <option value="PAUSED">已暂停</option>
          <option value="COMPLETED">已完成</option>
          <option value="FAILED">失败</option>
        </select>
        <div className="task-list">
          {filtered.map((task) => (
            <button
              type="button"
              key={task.id}
              className={`task-list-item ${selectedTaskId === task.id ? "is-selected" : ""}`}
              onClick={() => onSelect(task.id)}
            >
              <span className="task-question">{task.question}</span>
              <span className="task-meta">
                <StatusBadge status={task.status} compact />
                <time>{formatRelative(task.updated_at)}</time>
              </span>
              <span className="task-progress" aria-hidden="true">
                <span style={{ width: `${task.progress * 100}%` }} />
              </span>
            </button>
          ))}
          {filtered.length === 0 && (
            <div className="list-empty">没有符合条件的研究任务。</div>
          )}
        </div>
      </div>

      <div className="provider-panel">
        <span className="section-label">Provider 状态</span>
        <ProviderRow
          icon={<Sparkles size={14} />}
          label="LLM"
          provider={health?.llm.provider ?? "—"}
          ready={health?.llm.status === "ready"}
        />
        <ProviderRow
          icon={<FlaskConical size={14} />}
          label="Search"
          provider={health?.search.provider ?? "—"}
          ready={health?.search.status === "ready"}
        />
      </div>
    </aside>
  );
}

function ProviderRow({
  icon,
  label,
  provider,
  ready,
}: {
  icon: React.ReactNode;
  label: string;
  provider: string;
  ready: boolean;
}) {
  return (
    <div className="provider-row">
      <span className="provider-icon">{icon}</span>
      <span>
        <small>{label}</small>
        <strong>{provider}</strong>
      </span>
      <i className={ready ? "is-ready" : ""} title={ready ? "可用" : "未配置"} />
    </div>
  );
}

function formatRelative(value: string) {
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 60_000));
  if (minutes < 1) return "刚刚";
  if (minutes < 60) return `${minutes} 分钟前`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} 小时前`;
  return new Intl.DateTimeFormat("zh-CN", { month: "short", day: "numeric" }).format(
    new Date(value),
  );
}
