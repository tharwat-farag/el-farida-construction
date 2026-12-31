import type { ObservabilityRun } from "@/types/observability";

export function filterRuns(
  runs: ObservabilityRun[],
  opts: { status?: string; mode?: string; search?: string }
): ObservabilityRun[] {
  const st = (opts.status ?? "all").toLowerCase();
  const mode = (opts.mode ?? "all").toLowerCase();
  const q = (opts.search ?? "").trim().toLowerCase();

  return runs.filter((r) => {
    if (st !== "all" && (r.status || "").toLowerCase() !== st) return false;
    if (mode !== "all" && (r.mode || "").toLowerCase() !== mode) return false;
    if (q) {
      const hay = `${r.run_id} ${r.company_filter ?? ""} ${r.mode}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function sortRunsByTimestamp(
  runs: ObservabilityRun[],
  direction: "asc" | "desc" = "desc"
): ObservabilityRun[] {
  const mult = direction === "asc" ? 1 : -1;
  return [...runs].sort((a, b) => {
    const ta = new Date(a.started_at).getTime();
    const tb = new Date(b.started_at).getTime();
    return (ta - tb) * mult;
  });
}

export function computePassRate(passed: number, total: number): number | null {
  if (total <= 0) return null;
  return Math.round((passed / total) * 1000) / 10;
}

export function formatDurationMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}
