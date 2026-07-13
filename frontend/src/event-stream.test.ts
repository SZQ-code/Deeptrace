import { describe, expect, it } from "vitest";

import { mergeEvents } from "./event-stream";
import type { RunEvent } from "./types";

function event(sequence: number, summary = `event ${sequence}`): RunEvent {
  return {
    id: `00000000-0000-0000-0000-${String(sequence).padStart(12, "0")}`,
    sequence,
    type: sequence === 3 ? "TASK_COMPLETED" : "TASK_CREATED",
    actor: "test",
    summary,
    data: {},
    created_at: "2026-07-13T00:00:00Z",
  };
}

describe("mergeEvents", () => {
  it("deduplicates replayed SSE events and preserves sequence order", () => {
    const merged = mergeEvents([event(1), event(2)], [event(2, "replayed"), event(3)]);

    expect(merged.map((item) => item.sequence)).toEqual([1, 2, 3]);
    expect(merged[1].summary).toBe("replayed");
  });
});
