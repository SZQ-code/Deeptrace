import { CheckCheck, Copy, FileText } from "lucide-react";
import { useState } from "react";

import type { Report } from "../types";

export function ReportPanel({ report }: { report: Report | null }) {
  const [copied, setCopied] = useState(false);
  if (!report) {
    return <div className="content-empty">Writer 尚未生成研究报告。</div>;
  }

  const copy = async () => {
    await navigator.clipboard.writeText(report.markdown);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  return (
    <section className="report-workspace">
      <header className="report-toolbar">
        <div>
          <FileText size={18} />
          <span>
            <small>REPORT VERSION</small>
            <strong>V{report.version}</strong>
          </span>
        </div>
        <div className="report-citation-count">
          {report.cited_claim_ids.length} 主张 · {report.cited_evidence_ids.length} 证据
        </div>
        <button type="button" onClick={() => void copy()}>
          {copied ? <CheckCheck size={15} /> : <Copy size={15} />}
          {copied ? "已复制" : "复制 Markdown"}
        </button>
      </header>
      <article className="report-document">{renderMarkdown(report.markdown)}</article>
    </section>
  );
}

function renderMarkdown(markdown: string) {
  return markdown.split("\n").map((line, index) => {
    if (line.startsWith("### ")) return <h3 key={index}>{line.slice(4)}</h3>;
    if (line.startsWith("## ")) return <h2 key={index}>{line.slice(3)}</h2>;
    if (line.startsWith("# ")) return <h1 key={index}>{line.slice(2)}</h1>;
    if (line.startsWith("- ")) return <li key={index}>{line.slice(2)}</li>;
    if (!line.trim()) return <div className="report-spacer" key={index} />;
    return <p key={index}>{line}</p>;
  });
}
