import { AlertCircle, Clock3, Database, SearchCheck } from "lucide-react";

import type { TaskDetail } from "../types";

export function InsightRail({ detail }: { detail: TaskDetail }) {
  const limits = detail.task.request.limits;
  const searchRatio = Math.min(1, detail.search_queries_used / limits.max_search_queries);
  const evidence = detail.evidence.slice(-3).reverse();

  return (
    <aside className="insight-rail">
      <section className="rail-section quality-glance">
        <span className="section-label">实时质量</span>
        <div className="glance-value">
          <strong>{detail.quality?.total_score ?? "—"}</strong>
          <span>{detail.quality ? "/ 100" : "等待审计"}</span>
        </div>
        <div className="rail-metric">
          <span>引用覆盖</span>
          <strong>
            {detail.quality ? `${Math.round(detail.quality.citation_coverage * 100)}%` : "—"}
          </strong>
        </div>
        <div className="rail-metric">
          <span>来源多样性</span>
          <strong>
            {detail.quality ? `${Math.round(detail.quality.source_diversity * 100)}%` : "—"}
          </strong>
        </div>
      </section>

      <section className="rail-section budget-glance">
        <span className="section-label">预算进度</span>
        <RailProgress
          icon={<SearchCheck size={14} />}
          label="检索"
          value={detail.search_queries_used}
          total={limits.max_search_queries}
          ratio={searchRatio}
        />
        <RailProgress
          icon={<Database size={14} />}
          label="证据"
          value={detail.evidence.length}
          total={Math.max(detail.evidence.length, limits.max_subquestions * 2)}
          ratio={Math.min(1, detail.evidence.length / (limits.max_subquestions * 2))}
        />
        <RailProgress
          icon={<Clock3 size={14} />}
          label="研究轮次"
          value={detail.research_round}
          total={limits.max_research_rounds + 1}
          ratio={detail.research_round / (limits.max_research_rounds + 1)}
        />
      </section>

      <section className="rail-section latest-evidence">
        <span className="section-label">最新证据</span>
        {evidence.map((item) => (
          <a href={item.url} target="_blank" rel="noreferrer" key={item.id}>
            <span>{new URL(item.url).hostname}</span>
            <strong>{item.title}</strong>
          </a>
        ))}
        {evidence.length === 0 && <p className="rail-empty">等待 Researcher 收集来源。</p>}
      </section>

      <section className="rail-section limitation-list">
        <span className="section-label">局限与待办</span>
        {detail.limitations.map((item) => (
          <div key={item}>
            <AlertCircle size={14} />
            <span>{item}</span>
          </div>
        ))}
        {detail.limitations.length === 0 && (
          <div className="is-clear">
            <span className="clear-mark">✓</span>
            <span>当前没有已记录的研究局限。</span>
          </div>
        )}
      </section>
    </aside>
  );
}

function RailProgress({
  icon,
  label,
  value,
  total,
  ratio,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  total: number;
  ratio: number;
}) {
  return (
    <div className="rail-progress">
      <div>
        <span>
          {icon} {label}
        </span>
        <strong>
          {value} / {total}
        </strong>
      </div>
      <i>
        <span style={{ width: `${Math.min(1, ratio) * 100}%` }} />
      </i>
    </div>
  );
}
