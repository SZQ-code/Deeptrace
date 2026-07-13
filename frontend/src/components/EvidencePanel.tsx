import { ArrowUpRight, Link2, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";

import type { Claim, ClaimEvidence, EvidenceItem } from "../types";

export function EvidencePanel({
  evidence,
  claims,
  links,
}: {
  evidence: EvidenceItem[];
  claims: Claim[];
  links: ClaimEvidence[];
}) {
  const [subquestion, setSubquestion] = useState("ALL");
  const [source, setSource] = useState("ALL");
  const subquestions = useMemo(
    () => [...new Set(evidence.map((item) => item.subquestion_id))],
    [evidence],
  );
  const sources = useMemo(
    () => [...new Set(evidence.map((item) => item.source_type))],
    [evidence],
  );
  const filtered = evidence.filter(
    (item) =>
      (subquestion === "ALL" || item.subquestion_id === subquestion) &&
      (source === "ALL" || item.source_type === source),
  );

  if (evidence.length === 0) {
    return <div className="content-empty">Evidence Engine 尚未收录证据。</div>;
  }

  return (
    <section className="evidence-workspace">
      <div className="evidence-toolbar">
        <div>
          <span className="panel-kicker">EVIDENCE STORE</span>
          <h2>{evidence.length} 条可追溯证据</h2>
        </div>
        <div className="filter-row">
          <select value={subquestion} onChange={(event) => setSubquestion(event.target.value)}>
            <option value="ALL">全部子问题</option>
            {subquestions.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
          <select value={source} onChange={(event) => setSource(event.target.value)}>
            <option value="ALL">全部来源</option>
            {sources.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="claim-ledger">
        {claims.map((claim) => {
          const claimLinks = links.filter((link) => link.claim_id === claim.id);
          return (
            <article className="claim-row" key={claim.id}>
              <span className={`verdict verdict-${claim.verdict.toLowerCase()}`}>
                {claim.verdict}
              </span>
              <div>
                <strong>{claim.text}</strong>
                <small>
                  置信度 {Math.round(claim.confidence * 100)}% · {claimLinks.length} 条证据关系
                </small>
              </div>
              <ShieldCheck size={18} />
            </article>
          );
        })}
      </div>

      <div className="evidence-grid">
        {filtered.map((item) => {
          const itemLinks = links.filter((link) => link.evidence_id === item.id);
          return (
            <article className="evidence-card" key={item.id}>
              <div className="evidence-card-topline">
                <span>{item.source_type}</span>
                <code>{item.subquestion_id}</code>
              </div>
              <h3>{item.title}</h3>
              <p>{item.excerpt}</p>
              {itemLinks.length > 0 && (
                <div className="evidence-relations">
                  <Link2 size={13} />
                  {itemLinks.map((link) => link.relation).join(" · ")}
                </div>
              )}
              <footer>
                <span>{new URL(item.url).hostname}</span>
                <a href={item.url} target="_blank" rel="noreferrer">
                  查看来源 <ArrowUpRight size={14} />
                </a>
              </footer>
            </article>
          );
        })}
      </div>
    </section>
  );
}
