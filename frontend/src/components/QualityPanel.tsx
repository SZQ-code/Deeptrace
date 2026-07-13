import { AlertTriangle, CheckCircle2 } from "lucide-react";

import type { QualityReport } from "../types";

export function QualityPanel({ quality }: { quality: QualityReport | null }) {
  if (!quality) {
    return <div className="content-empty">Auditor 尚未生成质量评测。</div>;
  }

  const metrics = [
    ["引用覆盖", quality.citation_coverage, "关键主张被有效引用覆盖的比例"],
    ["引用支持", quality.citation_support, "证据关系真正支持主张的比例"],
    ["来源多样性", quality.source_diversity, "独立来源域名的覆盖程度"],
    ["任务完整度", quality.task_completeness, "已得到结论的主张比例"],
  ] as const;

  return (
    <section className="quality-workspace">
      <div className="quality-score-hero">
        <div
          className="score-ring"
          style={{ "--score": `${quality.total_score * 3.6}deg` } as React.CSSProperties}
        >
          <span>
            <strong>{quality.total_score}</strong>
            <small>/ 100</small>
          </span>
        </div>
        <div>
          <span className="panel-kicker">AUDIT RESULT</span>
          <h2>{quality.total_score >= 80 ? "证据链通过审计" : "报告仍需补强"}</h2>
          <p>分数由确定性代码计算，不由 Writer Agent 自评。</p>
        </div>
      </div>

      <div className="quality-metrics">
        {metrics.map(([label, value, description]) => (
          <article key={label}>
            <div>
              <span>{label}</span>
              <strong>{Math.round(value * 100)}%</strong>
            </div>
            <div className="metric-track">
              <span style={{ width: `${value * 100}%` }} />
            </div>
            <p>{description}</p>
          </article>
        ))}
      </div>

      <div className={`audit-findings ${quality.issues.length === 0 ? "is-clear" : ""}`}>
        {quality.issues.length === 0 ? (
          <>
            <CheckCircle2 size={19} />
            <div>
              <strong>未发现阻断性问题</strong>
              <p>引用存在性、支持关系与任务完整度均达到当前阈值。</p>
            </div>
          </>
        ) : (
          <>
            <AlertTriangle size={19} />
            <div>
              <strong>{quality.issues.length} 个待处理问题</strong>
              <ul>
                {quality.issues.map((issue) => (
                  <li key={issue}>{issue}</li>
                ))}
              </ul>
            </div>
          </>
        )}
      </div>
    </section>
  );
}
