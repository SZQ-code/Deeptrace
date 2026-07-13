import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ReportPanel } from "./ReportPanel";

describe("ReportPanel", () => {
  it("renders persisted citation links as safe external links", () => {
    render(
      <ReportPanel
        report={{
          id: "report-1",
          task_id: "task-1",
          markdown:
            "# 研究报告\n\n## 引用来源\n\n- [E1 · 官方资料](https://example.gov/source) — `evidence-1`",
          cited_claim_ids: ["claim-1"],
          cited_evidence_ids: ["evidence-1"],
          version: 1,
          created_at: "2026-07-13T08:00:00Z",
        }}
      />,
    );

    const source = screen.getByRole("link", { name: "E1 · 官方资料" });
    expect(source).toHaveAttribute("href", "https://example.gov/source");
    expect(source).toHaveAttribute("target", "_blank");
    expect(source).toHaveAttribute("rel", "noreferrer");
  });

  it("does not turn non-http markdown destinations into links", () => {
    render(
      <ReportPanel
        report={{
          id: "report-1",
          task_id: "task-1",
          markdown: "# 研究报告\n\n[危险链接](javascript:alert(1))",
          cited_claim_ids: [],
          cited_evidence_ids: [],
          version: 1,
          created_at: "2026-07-13T08:00:00Z",
        }}
      />,
    );

    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
});
