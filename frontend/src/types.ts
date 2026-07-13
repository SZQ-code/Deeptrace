export type TaskStatus =
  | "CREATED"
  | "RUNNING"
  | "WAITING_APPROVAL"
  | "RETRYING"
  | "PAUSED"
  | "COMPLETED"
  | "PARTIAL"
  | "FAILED"
  | "CANCELLED";

export type ResearchMode = "AUTO" | "REVIEW_PLAN";

export interface BudgetLimits {
  max_subquestions: number;
  max_search_queries: number;
  max_research_rounds: number;
  max_report_revisions: number;
  max_runtime_seconds: number;
  max_tokens: number;
}

export interface ResearchRequest {
  question: string;
  language: string;
  mode: ResearchMode;
  limits: BudgetLimits;
}

export interface TaskSummary {
  id: string;
  question: string;
  status: TaskStatus;
  progress: number;
  mode: ResearchMode;
  created_at: string;
  updated_at: string;
}

export interface ResearchTask {
  id: string;
  request: ResearchRequest;
  status: TaskStatus;
  progress: number;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  failure_code: string | null;
  failure_message: string | null;
}

export interface SubQuestion {
  id: string;
  question: string;
  priority: number;
  suggested_queries: string[];
  source_preferences: string[];
  completion_criteria: string[];
}

export interface ResearchPlan {
  task_id: string;
  summary: string;
  subquestions: SubQuestion[];
  completion_criteria: string[];
  version: number;
  approved_at: string | null;
}

export interface EvidenceItem {
  id: string;
  task_id: string;
  subquestion_id: string;
  url: string;
  canonical_url: string;
  title: string;
  author: string | null;
  published_at: string | null;
  source_type: string;
  excerpt: string;
  content_hash: string;
  retrieved_at: string;
  provider_metadata: Record<string, unknown>;
}

export interface Claim {
  id: string;
  task_id: string;
  text: string;
  importance: number;
  verdict: "SUPPORTED" | "DISPUTED" | "INSUFFICIENT";
  confidence: number;
}

export interface ClaimEvidence {
  claim_id: string;
  evidence_id: string;
  relation: "SUPPORTS" | "CONTRADICTS" | "CONTEXT";
  rationale: string;
}

export interface Report {
  id: string;
  task_id: string;
  markdown: string;
  cited_claim_ids: string[];
  cited_evidence_ids: string[];
  version: number;
  created_at: string;
}

export interface QualityReport {
  id: string;
  task_id: string;
  citation_coverage: number;
  citation_support: number;
  source_diversity: number;
  task_completeness: number;
  total_score: number;
  issues: string[];
  created_at: string;
}

export interface TaskDetail {
  task: ResearchTask;
  plan: ResearchPlan | null;
  evidence: EvidenceItem[];
  claims: Claim[];
  claim_evidence: ClaimEvidence[];
  report: Report | null;
  quality: QualityReport | null;
  limitations: string[];
  research_round: number;
  search_queries_used: number;
  report_revisions: number;
}

export type EventType =
  | "TASK_CREATED"
  | "PLAN_CREATED"
  | "WAITING_APPROVAL"
  | "PLAN_APPROVED"
  | "RESEARCH_STARTED"
  | "SEARCH_COMPLETED"
  | "EVIDENCE_ADDED"
  | "CLAIMS_VERIFIED"
  | "REPORT_DRAFTED"
  | "QUALITY_EVALUATED"
  | "TASK_PAUSED"
  | "TASK_RESUMED"
  | "TASK_COMPLETED"
  | "TASK_PARTIAL"
  | "TASK_FAILED"
  | "TASK_CANCELLED";

export interface RunEvent {
  id: string;
  sequence: number;
  type: EventType;
  actor: string;
  summary: string;
  data: Record<string, unknown>;
  created_at: string;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  llm: { provider: string; status: "ready" | "missing_credentials" };
  search: { provider: string; status: "ready" | "missing_credentials" };
}

export const DEFAULT_LIMITS: BudgetLimits = {
  max_subquestions: 6,
  max_search_queries: 18,
  max_research_rounds: 2,
  max_report_revisions: 1,
  max_runtime_seconds: 600,
  max_tokens: 120_000,
};

export const TERMINAL_STATUSES: TaskStatus[] = [
  "COMPLETED",
  "PARTIAL",
  "FAILED",
  "CANCELLED",
];
