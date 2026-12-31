import assert from "node:assert/strict";
import test from "node:test";
import {
  computePassRate,
  filterRuns,
  formatDurationMs,
  sortRunsByTimestamp,
} from "./observability.ts";
import type { ObservabilityRun } from "../types/observability.ts";

const sampleRuns: ObservabilityRun[] = [
  {
    run_id: "run-1",
    started_at: "2026-12-31T15:00:00Z",
    finished_at: "2026-12-31T15:00:01Z",
    duration_ms: 1000,
    mode: "full",
    company_filter: "ELFARIDA-DEMO",
    status: "success",
    dq_passed: true,
    bronze_dataset_count: 18,
    silver_table_count: 18,
    gold_table_count: 10,
    rejected_count: 0,
    error_message: null,
    has_dq_summary: true,
  },
  {
    run_id: "run-2",
    started_at: "2026-12-31T16:00:00Z",
    finished_at: "2026-12-31T16:00:00.250Z",
    duration_ms: 250,
    mode: "full",
    company_filter: "ELFARIDA-DEMO",
    status: "failed",
    dq_passed: false,
    bronze_dataset_count: 0,
    silver_table_count: 18,
    gold_table_count: 10,
    rejected_count: 2,
    error_message: "DQ check failed",
    has_dq_summary: true,
  },
];

test("filterRuns filters by status, mode, and search", () => {
  assert.equal(filterRuns(sampleRuns, { status: "success" }).length, 1);
  assert.equal(filterRuns(sampleRuns, { status: "failed" }).length, 1);
  assert.equal(filterRuns(sampleRuns, { search: "run-2" }).length, 1);
  assert.equal(filterRuns(sampleRuns, { mode: "bronze" }).length, 0);
});

test("sortRunsByTimestamp sorts ascending and descending", () => {
  assert.equal(sortRunsByTimestamp(sampleRuns, "desc")[0].run_id, "run-2");
  assert.equal(sortRunsByTimestamp(sampleRuns, "asc")[0].run_id, "run-1");
});

test("computePassRate and formatDurationMs handle edge cases", () => {
  assert.equal(computePassRate(54, 54), 100);
  assert.equal(computePassRate(27, 54), 50);
  assert.equal(computePassRate(0, 0), null);
  assert.equal(formatDurationMs(250), "250 ms");
  assert.equal(formatDurationMs(1250), "1.25 s");
  assert.equal(formatDurationMs(null), "—");
});
