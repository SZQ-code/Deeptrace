import { CheckCheck, Copy, FileText } from "lucide-react";
import { type ReactNode, useState } from "react";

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
  const nodes: ReactNode[] = [];
  let listItems: { index: number; text: string }[] = [];

  const flushList = () => {
    if (!listItems.length) return;
    nodes.push(
      <ul key={`list-${listItems[0].index}`}>
        {listItems.map((item) => (
          <li key={item.index}>{renderInlineLinks(item.text, `list-${item.index}`)}</li>
        ))}
      </ul>,
    );
    listItems = [];
  };

  markdown.split("\n").forEach((line, index) => {
    if (line.startsWith("- ")) {
      listItems.push({ index, text: line.slice(2) });
      return;
    }
    flushList();
    if (line.startsWith("### ")) nodes.push(<h3 key={index}>{line.slice(4)}</h3>);
    else if (line.startsWith("## ")) nodes.push(<h2 key={index}>{line.slice(3)}</h2>);
    else if (line.startsWith("# ")) nodes.push(<h1 key={index}>{line.slice(2)}</h1>);
    else if (!line.trim()) nodes.push(<div className="report-spacer" key={index} />);
    else nodes.push(<p key={index}>{renderInlineLinks(line, `line-${index}`)}</p>);
  });
  flushList();
  return nodes;
}

function renderInlineLinks(text: string, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const pattern = /\[([^\]]+)]\((https?:\/\/[^\s)]+)\)/g;
  let cursor = 0;
  for (const match of text.matchAll(pattern)) {
    const index = match.index;
    if (index > cursor) nodes.push(text.slice(cursor, index));
    nodes.push(
      <a href={match[2]} key={`${keyPrefix}-${index}`} target="_blank" rel="noreferrer">
        {match[1]}
      </a>,
    );
    cursor = index + match[0].length;
  }
  if (cursor < text.length) nodes.push(text.slice(cursor));
  return nodes;
}
