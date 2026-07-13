import { expect, test, type Page, type Route } from "@playwright/test";

const TASK_ID = "11111111-1111-4111-8111-111111111111";
const NOW = "2026-07-13T08:00:00Z";

test("创建、审批、查看证据、报告与质量", async ({ page }) => {
  let created = false;
  let approved = false;
  await mockApi(page, () => ({ created, approved }), (next) => {
    created = next.created;
    approved = next.approved;
  });

  await page.goto("/");
  await expect(page.getByText("先追溯，")).toBeVisible();
  await page.getByRole("button", { name: "开始第一项研究" }).click();
  await page.getByPlaceholder(/对比 LangGraph/).fill("DeepTrace 如何保证研究结论都能追溯到证据？");
  await page.getByRole("button", { name: "先审计划" }).click();
  await page.getByRole("button", { name: "创建研究" }).click();

  await expect(page.getByRole("heading", { name: "确认研究路径" })).toBeVisible();
  await page.getByRole("button", { name: "批准并继续" }).click();

  await page.getByRole("button", { name: /证据库/ }).click();
  await expect(page.getByRole("heading", { name: "DeepTrace 官方架构说明" })).toBeVisible();
  await expect(page.getByText(/SUPPORTED/).first()).toBeVisible();

  await page.getByRole("button", { name: /最终报告/ }).click();
  await expect(page.getByRole("heading", { name: "DeepTrace 研究报告" })).toBeVisible();

  await page.getByRole("button", { name: /质量评测/ }).click();
  await expect(page.getByText("证据链通过审计")).toBeVisible();
  await expect(page.locator(".quality-workspace .score-ring strong")).toHaveText("100");
});

async function mockApi(
  page: Page,
  state: () => { created: boolean; approved: boolean },
  setState: (state: { created: boolean; approved: boolean }) => void,
) {
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const current = state();

    if (path.endsWith("/health")) {
      return json(route, {
        status: "ok",
        service: "deeptrace-api",
        version: "0.1.0",
        environment: "test",
        llm: { provider: "fake", status: "ready" },
        search: { provider: "fake", status: "ready" },
      });
    }
    if (path.endsWith("/research-tasks") && request.method() === "GET") {
      return json(route, current.created ? [summary(current.approved)] : []);
    }
    if (path.endsWith("/research-tasks") && request.method() === "POST") {
      setState({ ...current, created: true });
      return json(route, summary(false), 202);
    }
    if (path.endsWith("/approve")) {
      setState({ created: true, approved: true });
      return json(route, { task_id: TASK_ID, accepted: true }, 202);
    }
    if (path.endsWith("/events/history")) {
      return json(route, events(current.approved));
    }
    if (path.endsWith("/events")) {
      return route.fulfill({ status: 200, contentType: "text/event-stream", body: "" });
    }
    if (path.endsWith(TASK_ID)) {
      return json(route, detail(current.approved));
    }
    return route.abort();
  });
}

function json(route: Route, body: unknown, status = 200) {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

function summary(approved: boolean) {
  return {
    id: TASK_ID,
    question: "DeepTrace 如何保证研究结论都能追溯到证据？",
    status: approved ? "COMPLETED" : "WAITING_APPROVAL",
    progress: approved ? 1 : 0.15,
    mode: "REVIEW_PLAN",
    created_at: NOW,
    updated_at: NOW,
  };
}

function detail(approved: boolean) {
  const request = {
    question: "DeepTrace 如何保证研究结论都能追溯到证据？",
    language: "zh-CN",
    mode: "REVIEW_PLAN",
    limits: {
      max_subquestions: 6,
      max_search_queries: 18,
      max_research_rounds: 2,
      max_report_revisions: 1,
      max_runtime_seconds: 600,
      max_tokens: 120000,
    },
  };
  const plan = {
    task_id: TASK_ID,
    summary: "从系统架构、证据模型与质量评测三个维度验证可追溯性。",
    subquestions: [
      {
        id: "sq-foundations",
        question: "DeepTrace 如何建立主张与证据之间的稳定关系？",
        priority: 5,
        suggested_queries: ["DeepTrace evidence graph"],
        source_preferences: ["OFFICIAL", "ACADEMIC"],
        completion_criteria: ["找到两个独立来源"],
      },
    ],
    completion_criteria: ["关键主张均绑定证据"],
    version: 1,
    approved_at: approved ? NOW : null,
  };
  const evidence = approved
    ? [
        {
          id: "22222222-2222-4222-8222-222222222222",
          task_id: TASK_ID,
          subquestion_id: "sq-foundations",
          url: "https://example.com/deeptrace",
          canonical_url: "https://example.com/deeptrace",
          title: "DeepTrace 官方架构说明",
          author: null,
          published_at: null,
          source_type: "OFFICIAL",
          excerpt: "每条可核查主张都通过稳定标识关联到已经持久化的证据片段。",
          content_hash: "a".repeat(64),
          retrieved_at: NOW,
          provider_metadata: {},
        },
      ]
    : [];
  const claims = approved
    ? [
        {
          id: "33333333-3333-4333-8333-333333333333",
          task_id: TASK_ID,
          text: "DeepTrace 使用结构化关系保持结论可追溯。",
          importance: 1,
          verdict: "SUPPORTED",
          confidence: 0.95,
        },
      ]
    : [];
  return {
    task: {
      id: TASK_ID,
      request,
      status: approved ? "COMPLETED" : "WAITING_APPROVAL",
      progress: approved ? 1 : 0.15,
      created_at: NOW,
      updated_at: NOW,
      completed_at: approved ? NOW : null,
      failure_code: null,
      failure_message: null,
    },
    plan,
    evidence,
    claims,
    claim_evidence: approved
      ? [
          {
            claim_id: claims[0].id,
            evidence_id: evidence[0].id,
            relation: "SUPPORTS",
            rationale: "来源直接说明结构化映射。",
          },
        ]
      : [],
    report: approved
      ? {
          id: "44444444-4444-4444-8444-444444444444",
          task_id: TASK_ID,
          markdown: "# DeepTrace 研究报告\n\n## 结论\n\n系统通过结构化证据链保证结论可追溯。",
          cited_claim_ids: [claims[0].id],
          cited_evidence_ids: [evidence[0].id],
          version: 1,
          created_at: NOW,
        }
      : null,
    quality: approved
      ? {
          id: "55555555-5555-4555-8555-555555555555",
          task_id: TASK_ID,
          citation_coverage: 1,
          citation_support: 1,
          source_diversity: 1,
          task_completeness: 1,
          total_score: 100,
          issues: [],
          created_at: NOW,
        }
      : null,
    limitations: [],
    research_round: approved ? 1 : 0,
    search_queries_used: approved ? 1 : 0,
    report_revisions: 0,
  };
}

function events(approved: boolean) {
  const types = approved
    ? ["TASK_CREATED", "WAITING_APPROVAL", "PLAN_APPROVED", "TASK_COMPLETED"]
    : ["TASK_CREATED", "WAITING_APPROVAL"];
  return types.map((type, index) => ({
    id: `66666666-6666-4666-8666-${String(index).padStart(12, "0")}`,
    sequence: index + 1,
    type,
    actor: "system",
    summary: type.replaceAll("_", " "),
    data: {},
    created_at: NOW,
  }));
}
