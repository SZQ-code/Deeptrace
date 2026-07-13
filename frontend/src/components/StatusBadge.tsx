import type { TaskStatus } from "../types";

const LABELS: Record<TaskStatus, string> = {
  CREATED: "已创建",
  RUNNING: "研究中",
  WAITING_APPROVAL: "待确认",
  RETRYING: "重试中",
  PAUSED: "已暂停",
  COMPLETED: "已完成",
  PARTIAL: "部分完成",
  FAILED: "失败",
  CANCELLED: "已取消",
};

export function StatusBadge({ status, compact = false }: { status: TaskStatus; compact?: boolean }) {
  return (
    <span className={`status-badge status-${status.toLowerCase()} ${compact ? "is-compact" : ""}`}>
      <span className="status-dot" aria-hidden="true" />
      {LABELS[status]}
    </span>
  );
}
