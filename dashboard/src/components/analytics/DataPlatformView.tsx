"use client";

import { useMemo, useState } from "react";
import { buildCsv } from "@/lib/analytics";
import {
  computePassRate,
  filterRuns,
  formatDurationMs,
  sortRunsByTimestamp,
} from "@/lib/observability";
import { useI18n } from "@/lib/i18n";
import {
  ContentContainer,
  EmptyState,
  PageHeader,
  SectionHeading,
  StatusBadge,
} from "@/components/portal/PortalPrimitives";
import {
  HorizontalBarChart,
  type HorizontalBarItem,
} from "@/components/executive/ExecutiveCharts";
import {
  downloadCsv,
  formatTimestampUtc,
} from "@/components/executive/format";
import type { ObservabilitySnapshot } from "@/types/observability";

export default function DataPlatformView({
  snapshot,
}: {
  snapshot: ObservabilitySnapshot;
}) {
  const { locale, t } = useI18n();
  const isAr = locale === "ar";

  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [modeFilter, setModeFilter] = useState<string>("all");
  const [search, setSearch] = useState<string>("");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const latest = snapshot.summary.latest_run;
  const dq = snapshot.latest_dq;
  const passRate = dq ? computePassRate(dq.passed_checks, dq.total_checks) : null;

  const modes = useMemo(
    () => Array.from(new Set(snapshot.runs.map((r) => r.mode))).sort(),
    [snapshot.runs]
  );

  const filteredRuns = useMemo(
    () =>
      sortRunsByTimestamp(
        filterRuns(snapshot.runs, {
          status: statusFilter,
          mode: modeFilter,
          search,
        }),
        sortDir
      ),
    [snapshot.runs, statusFilter, modeFilter, search, sortDir]
  );

  const layerBars: HorizontalBarItem[] = [
    {
      key: "bronze",
      label: isAr ? "طبقة Bronze (خام)" : "Bronze Layer (raw)",
      value: snapshot.medallion.bronze.total_rows,
      displayValue: `${snapshot.medallion.bronze.total_rows} ${isAr ? "صف" : "rows"}`,
      secondary: `(${snapshot.medallion.bronze.dataset_count} ${isAr ? "ملف" : "datasets"})`,
      color: "#f59e0b",
    },
    {
      key: "silver",
      label: isAr ? "طبقة Silver (منقاة)" : "Silver Layer (persisted)",
      value: snapshot.medallion.silver.total_rows,
      displayValue: `${snapshot.medallion.silver.total_rows} ${isAr ? "صف" : "rows"}`,
      secondary: `(${snapshot.medallion.silver.table_count} ${isAr ? "جدول" : "tables"})`,
      color: "#38bdf8",
    },
    {
      key: "gold",
      label: isAr ? "طبقة Gold (نجمية)" : "Gold Layer (star schema)",
      value: snapshot.medallion.gold.total_rows,
      displayValue: `${snapshot.medallion.gold.total_rows} ${isAr ? "صف" : "rows"}`,
      secondary: `(${snapshot.medallion.gold.dimension_count} dim + ${snapshot.medallion.gold.fact_count} fact)`,
      color: "#2dd4bf",
    },
  ];

  const exportRunsCsv = () => {
    const csv = buildCsv(
      [
        "Run ID",
        "Started At (UTC)",
        "Finished At (UTC)",
        "Duration (ms)",
        "Mode",
        "Company Filter",
        "Status",
        "DQ Passed",
        "Bronze Datasets",
        "Silver Tables",
        "Gold Tables",
        "Rejected Count",
        "Error",
      ],
      filteredRuns.map((r) => [
        r.run_id,
        r.started_at,
        r.finished_at ?? "",
        r.duration_ms ?? "",
        r.mode,
        r.company_filter ?? "",
        r.status,
        r.dq_passed === null ? "" : r.dq_passed ? "true" : "false",
        r.bronze_dataset_count,
        r.silver_table_count,
        r.gold_table_count,
        r.rejected_count,
        r.error_message ?? "",
      ])
    );
    downloadCsv("pipeline-run-history.csv", csv);
  };

  const recon = dq?.reconciliation;
  const fresh = dq?.freshness;

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={t.nav.groupAnalytics}
        title={isAr ? "مراقبة منصة البيانات" : "Data Platform Observability"}
        subtitle={
          isAr
            ? "بيانات تشغيل خط أنابيب Medallion، وسجل التشغيل الفعلي، وجودة البيانات، والمطابقة من مصدر البيانات إلى طبقة Gold."
            : "Pipeline health, persisted run history, Medallion layer counts, automated DQ checks, and Source-to-Gold reconciliation."
        }
        actions={
          <div className="exec-header-controls">
            <StatusBadge tone={latest?.status === "success" ? "ok" : latest?.status === "failed" ? "danger" : "neutral"}>
              {latest ? `${isAr ? "آخر تشغيل" : "Latest"}: ${latest.status.toUpperCase()}` : "NO DATA"}
            </StatusBadge>
            <StatusBadge tone="info">
              {snapshot.refresh_mode}
            </StatusBadge>
          </div>
        }
      />

      {/* Part B1 — Pipeline Summary KPIs */}
      <section className="kpi-grid" aria-label="Pipeline Health KPIs">
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "حالة آخر تشغيل" : "Latest Pipeline Status"}</div>
          <div className={`kpi-value ${latest?.status === "success" ? "positive" : latest?.status === "failed" ? "negative" : ""}`}>
            {latest ? latest.status.toUpperCase() : isAr ? "لا توجد بيانات" : "NO DATA"}
          </div>
          <div className="kpi-sub">
            {isAr ? "آخر نجاح" : "Last success"}:{" "}
            {formatTimestampUtc(snapshot.summary.last_successful_run?.finished_at ?? undefined, locale)}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "مدة آخر تشغيل" : "Last Run Duration"}</div>
          <div className="kpi-value">{formatDurationMs(latest?.duration_ms)}</div>
          <div className="kpi-sub">
            {isAr ? "النمط" : "Mode"}: {latest?.mode ?? "—"} · {latest?.company_filter ?? "all"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "إجمالي التشغيلات المسجلة" : "Recorded Runs"}</div>
          <div className="kpi-value">{snapshot.summary.total_runs}</div>
          <div className="kpi-sub">
            {isAr
              ? `ناجح: ${snapshot.summary.successful_runs} · فاشل: ${snapshot.summary.failed_runs}`
              : `success: ${snapshot.summary.successful_runs} · failed: ${snapshot.summary.failed_runs}`}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "نتيجة جودة البيانات" : "Latest DQ Result"}</div>
          <div className={`kpi-value ${dq?.ok ? "positive" : "negative"}`}>
            {dq ? `${dq.passed_checks}/${dq.total_checks}` : "—"}
          </div>
          <div className="kpi-sub">
            {passRate !== null ? `${passRate}%` : "—"} ·{" "}
            {fresh?.ok
              ? isAr
                ? "البيانات حديثة"
                : `Fresh (≤${fresh.max_age_hours}h)`
              : isAr
                ? "تحتاج تحديث"
                : "Stale / Unknown"}
          </div>
        </div>
      </section>

      {/* Part C — Medallion Architecture Monitoring */}
      <section className="exec-section">
        <SectionHeading
          title={isAr ? "مراقبة طبقات Medallion" : "Medallion Architecture Monitoring"}
          subtitle={
            isAr
              ? "مقارنة أعداد الجداول والصفوف. اختلاف الصفوف بين الطبقات طبيعي بسبب التنظيف والتجميع وليس فقداناً للبيانات."
              : "Row and dataset counts across layers. Count differences reflect filtering, deduplication, and aggregation — not data loss."
          }
        />

        <div className="arch-layers-grid">
          <article className="arch-layer-card">
            <div className="arch-layer-head">
              <span className="arch-layer-step">BRONZE</span>
              <StatusBadge tone="warn">{snapshot.medallion.bronze.dataset_count} {isAr ? "ملف" : "datasets"}</StatusBadge>
            </div>
            <h3 className="arch-layer-name">{isAr ? "طبقة الاستخراج الخام" : "Raw JSONL Snapshots"}</h3>
            <div className="exec-eq-val">{snapshot.medallion.bronze.total_rows} {isAr ? "صف" : "rows"}</div>
            <p className="arch-layer-role">
              {snapshot.medallion.bronze.source_run_id
                ? isAr
                  ? `آخر استخراج مسجل من التشغيل ${snapshot.medallion.bronze.source_run_id.slice(0, 8)}`
                  : `Recorded from full-extract run ${snapshot.medallion.bronze.source_run_id.slice(0, 8)}`
                : isAr
                  ? "غير متاح في السجل"
                  : "No Bronze extraction recorded"}
            </p>
          </article>

          <article className="arch-layer-card">
            <div className="arch-layer-head">
              <span className="arch-layer-step">SILVER</span>
              <StatusBadge tone="info">{snapshot.medallion.silver.table_count} {isAr ? "جدول" : "tables"}</StatusBadge>
            </div>
            <h3 className="arch-layer-name">{isAr ? "الجداول المنقاة الدائمة" : "Persisted Normalized Tables"}</h3>
            <div className="exec-eq-val">{snapshot.medallion.silver.total_rows} {isAr ? "صف" : "rows"}</div>
            <p className="arch-layer-role">
              {isAr
                ? `الصفوف المرفوضة: ${snapshot.medallion.silver.rejected_count}`
                : `Rejected rows tracked: ${snapshot.medallion.silver.rejected_count}`}
            </p>
          </article>

          <article className="arch-layer-card">
            <div className="arch-layer-head">
              <span className="arch-layer-step">GOLD</span>
              <StatusBadge tone="ok">
                {snapshot.medallion.gold.dimension_count} dim · {snapshot.medallion.gold.fact_count} fact
              </StatusBadge>
            </div>
            <h3 className="arch-layer-name">{isAr ? "المخطط النجمي التحليلي" : "Dimensional Star Schema"}</h3>
            <div className="exec-eq-val">{snapshot.medallion.gold.total_rows} {isAr ? "صف" : "rows"}</div>
            <p className="arch-layer-role">
              {isAr ? "آخر تصدير" : "Exported"}: {formatTimestampUtc(snapshot.exported_at, locale)}
            </p>
          </article>
        </div>

        <HorizontalBarChart
          title={isAr ? "مقارنة أحجام الطبقات (الصفوف)" : "Layer Row Volume Comparison"}
          subtitle={isAr ? "للمراقبة الهندسية فقط — لا يُتوقع تساوي الصفوف بين الطبقات" : "For observability only — row counts naturally differ across layers"}
          items={layerBars}
          emptyLabel={isAr ? "لا توجد إحصائيات طبقات" : "No layer statistics available"}
        />
      </section>

      {/* Part D — Data Quality Monitoring */}
      <section className="exec-section">
        <SectionHeading
          title={isAr ? "مراقبة جودة البيانات (DQ)" : "Data Quality Monitoring"}
          subtitle={
            snapshot.individual_checks_persisted
              ? isAr
                ? "نتائج كل فحص محفوظة"
                : "Individual check results persisted"
              : isAr
                ? "يتم حفظ الإجماليات والمطابقة والحداثة فقط في pipeline_runs؛ أسماء الفحوصات الفردية الناجحة لا تُخزَّن بشكل منفصل."
                : "Aggregate totals, reconciliation, and freshness are persisted in pipeline_runs. Individual passing check logs are not stored separately."
          }
        />

        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{isAr ? "فئة الفحص" : "DQ Category"}</th>
                  <th className="num">{isAr ? "العدد المتوقع في quality.py" : "Checks Defined"}</th>
                  <th>{isAr ? "الحالة" : "Latest Run Status"}</th>
                </tr>
              </thead>
              <tbody>
                {snapshot.dq_categories.map((cat) => (
                  <tr key={cat.key}>
                    <td><strong>{isAr ? cat.label_ar : cat.label_en}</strong></td>
                    <td className="num">{cat.expected_count}</td>
                    <td>
                      <StatusBadge tone={dq?.ok ? "ok" : dq ? "danger" : "neutral"}>
                        {dq?.ok
                          ? isAr
                            ? "ناجح (ضمن الإجمالي)"
                            : "PASS (aggregate)"
                          : dq
                            ? isAr
                              ? "تحقق من الأخطاء"
                              : "CHECK ERRORS"
                            : "—"}
                      </StatusBadge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Part E — Source-to-Gold Reconciliation */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">
              {isAr ? "المطابقة من المصدر إلى طبقة Gold" : "Source-to-Gold Reconciliation"}
            </h2>
            <p className="card-subtitle">
              {isAr
                ? `بدقة Decimal وبسماحية ${recon?.tolerance ?? "0.01"} فقط.`
                : `Exact decimal.Decimal reconciliation with tolerance ${recon?.tolerance ?? "0.01"}.`}
            </p>
          </div>
          <StatusBadge tone={recon?.ok ? "ok" : recon ? "danger" : "neutral"}>
            {recon?.ok ? "RECONCILED (PASS)" : recon ? "MISMATCH (FAIL)" : "NO DATA"}
          </StatusBadge>
        </div>

        {!recon ? (
          <EmptyState
            title={isAr ? "لا توجد بيانات مطابقة" : "No reconciliation data"}
            description={isAr ? "لم يتم تسجيل تفاصيل المطابقة بعد." : "Reconciliation details have not been exported yet."}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{isAr ? "النطاق" : "Domain"}</th>
                  <th>{isAr ? "العملة / الأساس" : "Scope"}</th>
                  <th className="num">{isAr ? "قيمة المصدر (Bronze)" : "Source (Bronze)"}</th>
                  <th className="num">{isAr ? "قيمة Gold" : "Gold"}</th>
                  <th className="num">{isAr ? "الفرق" : "Difference"}</th>
                  <th>{isAr ? "النتيجة" : "Result"}</th>
                </tr>
              </thead>
              <tbody>
                {recon.procurement.map((row, idx) => (
                  <tr key={`proc-${idx}`}>
                    <td><strong>{isAr ? "المشتريات (PO)" : "Procurement (PO)"}</strong></td>
                    <td>{row.currency_code}</td>
                    <td className="num">{row.bronze_total}</td>
                    <td className="num">{row.gold_total}</td>
                    <td className="num">{row.diff}</td>
                    <td><StatusBadge tone={row.ok ? "ok" : "danger"}>{row.ok ? "PASS" : "FAIL"}</StatusBadge></td>
                  </tr>
                ))}
                {recon.inventory.map((row, idx) => (
                  <tr key={`inv-cost-${idx}`}>
                    <td><strong>{isAr ? "المخزون (التكلفة)" : "Inventory (Cost)"}</strong></td>
                    <td>{row.currency_code}</td>
                    <td className="num">{row.bronze_cost}</td>
                    <td className="num">{row.gold_cost}</td>
                    <td className="num">{row.cost_diff}</td>
                    <td><StatusBadge tone={row.ok ? "ok" : "danger"}>{row.ok ? "PASS" : "FAIL"}</StatusBadge></td>
                  </tr>
                ))}
                {recon.inventory.map((row, idx) => (
                  <tr key={`inv-qty-${idx}`}>
                    <td><strong>{isAr ? "المخزون (الكمية)" : "Inventory (Qty)"}</strong></td>
                    <td>{isAr ? "وحدة" : "Units"}</td>
                    <td className="num">{row.bronze_qty}</td>
                    <td className="num">{row.gold_qty}</td>
                    <td className="num">{row.qty_diff}</td>
                    <td><StatusBadge tone={row.ok ? "ok" : "danger"}>{row.ok ? "PASS" : "FAIL"}</StatusBadge></td>
                  </tr>
                ))}
                {recon.finance.map((row, idx) => (
                  <tr key={`fin-dr-${idx}`}>
                    <td><strong>{isAr ? "المالية (مدين / دائن)" : "Finance (DR / CR)"}</strong></td>
                    <td>{isAr ? "عملة الأساس" : "Base"}</td>
                    <td className="num">{row.bronze_debit} / {row.bronze_credit}</td>
                    <td className="num">{row.gold_debit} / {row.gold_credit}</td>
                    <td className="num">{row.debit_diff} / {row.credit_diff}</td>
                    <td><StatusBadge tone={row.ok ? "ok" : "danger"}>{row.ok ? "PASS" : "FAIL"}</StatusBadge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Part B2 — Pipeline Run History */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{isAr ? "سجل تشغيلات خط البيانات" : "Pipeline Run History"}</h2>
            <p className="card-subtitle">
              {isAr
                ? "مأخوذ مباشرةً من جدول pipeline_runs — جميع الأوقات بتوقيت UTC."
                : "Exported directly from pipeline_runs — all timestamps displayed in UTC."}
            </p>
          </div>
          <div className="exec-table-controls">
            <input
              type="search"
              className="exec-input"
              placeholder={isAr ? "بحث برقم التشغيل..." : "Search run ID or company..."}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select
              className="exec-select"
              aria-label={isAr ? "تصفية الحالة" : "Filter status"}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">{isAr ? "كل الحالات" : "All Statuses"}</option>
              <option value="success">{isAr ? "ناجح" : "Success"}</option>
              <option value="failed">{isAr ? "فاشل" : "Failed"}</option>
            </select>
            <select
              className="exec-select"
              aria-label={isAr ? "تصفية النمط" : "Filter mode"}
              value={modeFilter}
              onChange={(e) => setModeFilter(e.target.value)}
            >
              <option value="all">{isAr ? "كل الأنماط" : "All Modes"}</option>
              {modes.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
            <button
              type="button"
              className="pill-btn"
              onClick={() => setSortDir((d) => (d === "desc" ? "asc" : "desc"))}
            >
              {sortDir === "desc" ? "↓" : "↑"}
            </button>
            <button
              type="button"
              className="pill-btn"
              onClick={exportRunsCsv}
              disabled={filteredRuns.length === 0}
            >
              {isAr ? "تصدير CSV" : "Export CSV"}
            </button>
          </div>
        </div>

        {filteredRuns.length === 0 ? (
          <EmptyState
            title={isAr ? "لا توجد تشغيلات مطابقة" : "No matching pipeline runs"}
            description={isAr ? "عدّل معايير التصفية." : "Adjust search or status filters."}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{isAr ? "معرّف التشغيل" : "Run ID"}</th>
                  <th>{isAr ? "البداية (UTC)" : "Started (UTC)"}</th>
                  <th className="num">{isAr ? "المدة" : "Duration"}</th>
                  <th>{isAr ? "النمط" : "Mode"}</th>
                  <th>{isAr ? "الشركة" : "Company"}</th>
                  <th>{isAr ? "الحالة" : "Status"}</th>
                  <th>{isAr ? "DQ" : "DQ"}</th>
                  <th>{isAr ? "ملاحظات" : "Error"}</th>
                </tr>
              </thead>
              <tbody>
                {filteredRuns.map((r) => (
                  <tr key={r.run_id}>
                    <td><strong>{r.run_id.slice(0, 8)}</strong></td>
                    <td>{formatTimestampUtc(r.started_at, locale)}</td>
                    <td className="num">{formatDurationMs(r.duration_ms)}</td>
                    <td>{r.mode}</td>
                    <td>{r.company_filter ?? "all"}</td>
                    <td>
                      <StatusBadge tone={r.status === "success" ? "ok" : "danger"}>
                        {r.status.toUpperCase()}
                      </StatusBadge>
                    </td>
                    <td>
                      <StatusBadge tone={r.dq_passed ? "ok" : r.dq_passed === false ? "danger" : "neutral"}>
                        {r.dq_passed === null ? "—" : r.dq_passed ? "PASS" : "FAIL"}
                      </StatusBadge>
                    </td>
                    <td>{r.error_message ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Part F — Execution Details & Honest Limitations */}
      <section className="exec-reliability-bar" aria-label="Pipeline Execution Details">
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "نمط التنفيذ" : "Execution Mode"}</span>
          <strong>{snapshot.execution_config.execution_mode} (no CDC / incremental)</strong>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "المهلة / المحاولات" : "Timeout / Retries"}</span>
          <strong>{snapshot.execution_config.default_timeout_seconds}s / {snapshot.execution_config.default_max_retries}</strong>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "استرداد القفل" : "Stale Lock Recovery"}</span>
          <strong>{snapshot.execution_config.stale_lock_seconds}s</strong>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "وضع CI" : "GitHub Actions CI"}</span>
          <strong>{snapshot.execution_config.ci_mode}</strong>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "اختبارات المنصة" : "Platform Tests"}</span>
          <strong>{snapshot.execution_config.automated_test_count} pytest</strong>
        </div>
      </section>
    </ContentContainer>
  );
}
