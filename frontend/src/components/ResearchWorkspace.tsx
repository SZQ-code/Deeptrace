import {
  Ban,
  BookOpenCheck,
  ClipboardCheck,
  FileText,
  FlaskConical,
  ListTree,
  Pause,
  Play,
  RotateCw,
} from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "../api";
import { useTaskStream } from "../hooks/useTaskStream";
import type { ResearchPlan } from "../types";
import { TERMINAL_STATUSES } from "../types";
import { EventTimeline } from "./EventTimeline";
import { EvidencePanel } from "./EvidencePanel";
import { InsightRail } from "./InsightRail";
import { PlanPanel } from "./PlanPanel";
import { QualityPanel } from "./QualityPanel";
import { ReportPanel } from "./ReportPanel";
import { ResearchGraph } from "./ResearchGraph";
import { StatusBadge } from "./StatusBadge";

type Tab = "trace" | "plan" | "evidence" | "report" | "quality";

export function ResearchWorkspace({
  taskId,
  onTaskChanged,
}: {
  taskId: string;
  onTaskChanged: () => void;
}) {
  const { detail, events, loading, error, streamState, refresh } = useTaskStream(
    taskId,
    onTaskChanged,
  );
  const [tab, setTab] = useState<Tab>("trace");
  const [actionError, setActionError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);

  useEffect(() => {
    setTab("trace");
  }, [taskId]);

  useEffect(() => {
    if (detail?.task.status === "WAITING_APPROVAL") setTab("plan");
  }, [detail?.task.status]);

  if (loading && !detail) {
    return <WorkspaceSkeleton />;
  }
  if (error || !detail) {
    return (
      <main className="workspace-error">
        <RotateCw size={24} />
        <h2>研究记录暂时无法读取</h2>
        <p>{error ?? "任务不存在或服务尚未就绪。"}</p>
        <button type="button" onClick={() => void refresh()}>
          重新读取
        </button>
      </main>
    );
  }

  const act = async (action: "pause" | "resume" | "cancel") => {
    setActing(true);
    setActionError(null);
    try {
      await api[action](taskId);
      await refresh();
    } catch (reason) {
      setActionError(reason instanceof Error ? reason.message : "任务操作未完成。");
    } finally {
      setActing(false);
    }
  };

  const decidePlan = async (approved: boolean, plan: ResearchPlan) => {
    await api.approve(taskId, approved, approved ? plan : undefined);
    await refresh();
    setTab(approved ? "trace" : "plan");
  };

  const task = detail.task;
  return (
    <main className="workspace-shell">
      <section className="workspace-main">
        <header className="workspace-header">
          <div className="question-block">
            <span className="eyebrow">
              TRACE / {task.id.slice(0, 8).toUpperCase()} · {task.request.mode}
            </span>
            <h1>{task.request.question}</h1>
            <div className="question-meta">
              <StatusBadge status={task.status} />
              <span>{Math.round(task.progress * 100)}% 完成</span>
              <span>更新于 {formatDate(task.updated_at)}</span>
            </div>
          </div>
          <div className="task-actions">
            {task.status === "RUNNING" && (
              <button type="button" disabled={acting} onClick={() => void act("pause")}>
                <Pause size={15} /> 暂停
              </button>
            )}
            {task.status === "PAUSED" && (
              <button type="button" disabled={acting} onClick={() => void act("resume")}>
                <Play size={15} /> 继续
              </button>
            )}
            {!TERMINAL_STATUSES.includes(task.status) && (
              <button
                type="button"
                className="danger-action"
                disabled={acting}
                onClick={() => void act("cancel")}
              >
                <Ban size={15} /> 取消
              </button>
            )}
          </div>
          {actionError && <div className="header-error">{actionError}</div>}
        </header>

        <nav className="workspace-tabs" aria-label="研究视图">
          <TabButton
            active={tab === "trace"}
            onClick={() => setTab("trace")}
            icon={<ListTree />}
            label="运行轨迹"
            count={events.length}
          />
          <TabButton
            active={tab === "plan"}
            onClick={() => setTab("plan")}
            icon={<ClipboardCheck />}
            label="研究计划"
            count={detail.plan?.subquestions.length}
          />
          <TabButton
            active={tab === "evidence"}
            onClick={() => setTab("evidence")}
            icon={<FlaskConical />}
            label="证据库"
            count={detail.evidence.length}
          />
          <TabButton
            active={tab === "report"}
            onClick={() => setTab("report")}
            icon={<FileText />}
            label="最终报告"
          />
          <TabButton
            active={tab === "quality"}
            onClick={() => setTab("quality")}
            icon={<BookOpenCheck />}
            label="质量评测"
          />
        </nav>

        <div className="workspace-content">
          {tab === "trace" && (
            <div className="trace-view">
              <ResearchGraph detail={detail} />
              <EventTimeline events={events} streamState={streamState} />
            </div>
          )}
          {tab === "plan" && (
            <PlanPanel plan={detail.plan} status={task.status} onDecision={decidePlan} />
          )}
          {tab === "evidence" && (
            <EvidencePanel
              evidence={detail.evidence}
              claims={detail.claims}
              links={detail.claim_evidence}
            />
          )}
          {tab === "report" && <ReportPanel report={detail.report} />}
          {tab === "quality" && <QualityPanel quality={detail.quality} />}
        </div>
      </section>
      <InsightRail detail={detail} />
    </main>
  );
}

function TabButton({
  active,
  onClick,
  icon,
  label,
  count,
}: {
  active: boolean;
  onClick: () => void;
  icon: React.ReactElement<{ size?: number }>;
  label: string;
  count?: number;
}) {
  return (
    <button type="button" className={active ? "is-active" : ""} onClick={onClick}>
      {icon}
      <span>{label}</span>
      {count !== undefined && <small>{count}</small>}
    </button>
  );
}

function WorkspaceSkeleton() {
  return (
    <main className="workspace-skeleton" aria-label="正在加载研究记录">
      <div className="skeleton-line is-short" />
      <div className="skeleton-line is-title" />
      <div className="skeleton-tabs" />
      <div className="skeleton-panel" />
    </main>
  );
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}
