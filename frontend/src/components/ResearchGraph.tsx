import { Check, CircleDashed } from "lucide-react";

import type { TaskDetail } from "../types";

const NODES = [
  { key: "intake", role: "INTAKE", label: "接收问题" },
  { key: "planner", role: "PLANNER", label: "研究计划" },
  { key: "researcher", role: "RESEARCHER", label: "检索取证" },
  { key: "verifier", role: "VERIFIER", label: "交叉验证" },
  { key: "writer", role: "WRITER", label: "报告写作" },
  { key: "auditor", role: "AUDITOR", label: "质量审计" },
] as const;

export function ResearchGraph({ detail }: { detail: TaskDetail }) {
  const completedCount = getCompletedCount(detail);
  const terminal = ["COMPLETED", "PARTIAL"].includes(detail.task.status);

  return (
    <section className="graph-panel" aria-labelledby="graph-title">
      <header className="panel-header graph-header">
        <div>
          <span className="panel-kicker">AGENT GRAPH</span>
          <h2 id="graph-title">研究执行链</h2>
        </div>
        <div className="graph-round">
          <small>RESEARCH ROUND</small>
          <strong>{String(detail.research_round).padStart(2, "0")}</strong>
        </div>
      </header>
      <div className="agent-graph">
        {NODES.map((node, index) => {
          const complete = terminal || index < completedCount;
          const active = !terminal && index === completedCount;
          return (
            <div
              className={`agent-node ${complete ? "is-complete" : ""} ${active ? "is-active" : ""}`}
              key={node.key}
            >
              <span className="agent-node-marker">
                {complete ? <Check size={15} /> : <CircleDashed size={15} />}
              </span>
              <small>{node.role}</small>
              <strong>{node.label}</strong>
              {index < NODES.length - 1 && <i className="graph-connector" aria-hidden="true" />}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function getCompletedCount(detail: TaskDetail) {
  if (detail.quality) return 6;
  if (detail.report) return 5;
  if (detail.claims.length > 0) return 4;
  if (detail.evidence.length > 0) return 3;
  if (detail.plan?.approved_at) return 2;
  if (detail.plan) return 1;
  return 0;
}
