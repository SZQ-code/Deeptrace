import type { RunEvent } from "./types";

export function mergeEvents(current: RunEvent[], incoming: RunEvent[]): RunEvent[] {
  const bySequence = new Map(current.map((event) => [event.sequence, event]));
  for (const event of incoming) {
    bySequence.set(event.sequence, event);
  }
  return [...bySequence.values()].sort((left, right) => left.sequence - right.sequence);
}

export const EVENT_TYPES: RunEvent["type"][] = [
  "TASK_CREATED",
  "PLAN_CREATED",
  "WAITING_APPROVAL",
  "PLAN_APPROVED",
  "RESEARCH_STARTED",
  "SEARCH_COMPLETED",
  "EVIDENCE_ADDED",
  "CLAIMS_VERIFIED",
  "REPORT_DRAFTED",
  "QUALITY_EVALUATED",
  "TASK_PAUSED",
  "TASK_RESUMED",
  "TASK_COMPLETED",
  "TASK_PARTIAL",
  "TASK_FAILED",
  "TASK_CANCELLED",
];
