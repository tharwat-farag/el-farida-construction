"use client";

import { useMemo, useState } from "react";
import {
  buildCsv,
  countProjectsByStatus,
  countPurchaseOrdersByStatus,
  filterProjects,
  getAvailableCompanies,
  getCompanyAnalytics,
  getPrimaryCurrency,
  getProcurementSplit,
  resolveDefaultCompanyCode,
} from "@/lib/analytics";
import { useI18n } from "@/lib/i18n";
import {
  ContentContainer,
  EmptyState,
  PageHeader,
  SectionHeading,
  StatusBadge,
} from "@/components/portal/PortalPrimitives";
import {
  DonutChart,
  HorizontalBarChart,
  type DonutSlice,
  type HorizontalBarItem,
} from "@/components/executive/ExecutiveCharts";
import type { GoldSnapshot } from "@/types/gold";

type ActivityFilter = "all" | "contracting" | "development";

const STATUS_COLORS: Record<string, string> = {
  in_progress: "#38bdf8",
  completed: "#2dd4bf",
  approved: "#19b5a5",
  received: "#2dd4bf",
  partially_received: "#38bdf8",
  on_hold: "#f59e0b",
  planned: "#a78bfa",
  draft: "#64748b",
  cancelled: "#f43f5e",
  rejected: "#f43f5e",
};

function statusTone(status: string): "ok" | "info" | "warn" | "danger" | "neutral" {
  const s = status.toLowerCase();
  if (s === "completed" || s === "received" || s === "posted") return "ok";
  if (s === "in_progress" || s === "approved" || s === "partially_received") return "info";
  if (s === "on_hold" || s === "draft" || s === "planned") return "warn";
  if (s === "cancelled" || s === "rejected") return "danger";
  return "neutral";
}

function formatMoney(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "ar" ? "ar-EG" : "en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

function formatCompact(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "ar" ? "ar-EG" : "en-US", {
    notation: "compact",
    maximumFractionDigits: 2,
  }).format(value);
}

function formatTimestamp(iso: string | undefined, locale: string): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${new Intl.DateTimeFormat(locale === "ar" ? "ar-EG" : "en-US", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(d)} UTC`;
}

function humanize(value: string): string {
  return value.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function downloadCsv(filename: string, content: string): void {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function ExecutiveDashboard({ snapshot }: { snapshot: GoldSnapshot }) {
  const { locale, t } = useI18n();
  const isAr = locale === "ar";
  const companyOptions = useMemo(() => getAvailableCompanies(snapshot), [snapshot]);

  const [selectedCompany, setSelectedCompany] = useState<string>(() =>
    resolveDefaultCompanyCode(snapshot)
  );
  const [activityFilter, setActivityFilter] = useState<ActivityFilter>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [projectSearch, setProjectSearch] = useState<string>("");

  const data = useMemo(
    () => getCompanyAnalytics(snapshot, selectedCompany),
    [snapshot, selectedCompany]
  );

  const labelStatus = (status: string): string => {
    const map: Record<string, { en: string; ar: string }> = {
      in_progress: { en: "In Progress", ar: "قيد التنفيذ" },
      completed: { en: "Completed", ar: "مكتمل" },
      on_hold: { en: "On Hold", ar: "معلق" },
      planned: { en: "Planned", ar: "مخطط" },
      cancelled: { en: "Cancelled", ar: "ملغي" },
      approved: { en: "Approved", ar: "معتمد" },
      draft: { en: "Draft", ar: "مسودة" },
      received: { en: "Received", ar: "مستلم" },
      partially_received: { en: "Partially Received", ar: "مستلم جزئياً" },
      contracting: { en: "Contracting", ar: "مقاولات" },
      development: { en: "Development", ar: "تطوير عقاري" },
      receipt: { en: "GRN Receipt", ar: "إضافة استلام" },
      issue: { en: "Site Issue", ar: "صرف موقع" },
      transfer_in: { en: "Transfer In", ar: "تحويل وارد" },
      transfer_out: { en: "Transfer Out", ar: "تحويل صادر" },
      adjustment_out: { en: "Adjustment Out", ar: "تسوية صرف" },
      reversal: { en: "Reversal", ar: "عكس حركة" },
    };
    const key = status.toLowerCase();
    return map[key] ? (isAr ? map[key].ar : map[key].en) : humanize(status);
  };

  if (!data) {
    return (
      <ContentContainer>
        <EmptyState
          title={isAr ? "بيانات الشركة غير متاحة" : "Company dataset unavailable"}
          description={
            isAr
              ? `لم يتم العثور على تحليلات Gold للشركة ${selectedCompany}.`
              : `No Gold analytics found for ${selectedCompany}.`
          }
        />
      </ContentContainer>
    );
  }

  const pm = snapshot.pipeline_meta;
  const projectCurrency = getPrimaryCurrency(data.projects, "EGP");
  const poCurrency = getPrimaryCurrency(data.purchase_orders, "EGP");
  const projectStatuses = countProjectsByStatus(data.projects);
  const completedCount =
    projectStatuses.find((s) => s.status === "completed")?.count ?? 0;
  const poStatuses = countPurchaseOrdersByStatus(data.purchase_orders);
  const procSplit = getProcurementSplit(data.purchase_orders);
  const totalMovementsCount = data.inventory_by_movement_type.reduce(
    (sum, m) => sum + m.count,
    0
  );
  const receiptMovementsCount =
    data.inventory_by_movement_type.find((m) => m.movement_type === "receipt")
      ?.count ?? 0;

  const filteredProjects = filterProjects(data.projects, {
    activity: activityFilter,
    status: statusFilter,
    search: projectSearch,
  });

  const projectDonutSlices: DonutSlice[] = projectStatuses.map((s) => ({
    key: s.status,
    label: labelStatus(s.status),
    value: s.count,
    color: STATUS_COLORS[s.status] ?? "#64748b",
    detail:
      s.amount > 0
        ? `${formatCompact(s.amount, locale)} ${projectCurrency}`
        : undefined,
  }));

  const poDonutSlices: DonutSlice[] = poStatuses.map((s) => ({
    key: s.status,
    label: labelStatus(s.status),
    value: s.count,
    color: STATUS_COLORS[s.status] ?? "#64748b",
    detail: `${formatCompact(s.amount, locale)} ${poCurrency}`,
  }));

  const portfolioBars: HorizontalBarItem[] = [...data.projects]
    .sort((a, b) => b.contract_value - a.contract_value || b.planned_budget - a.planned_budget)
    .slice(0, 6)
    .map((p) => ({
      key: p.project_id,
      label: `${p.project_code} — ${p.project_name}`,
      value: p.contract_value > 0 ? p.contract_value : p.planned_budget,
      displayValue:
        p.contract_value > 0
          ? `${formatCompact(p.contract_value, locale)} ${p.currency_code}`
          : `${formatCompact(p.planned_budget, locale)} ${p.currency_code}`,
      secondary:
        p.contract_value > 0
          ? `(${isAr ? "عقد" : "contract"})`
          : `(${isAr ? "ميزانية تقديرية" : "budget only"})`,
      color: p.contract_value > 0 ? "#2dd4bf" : "#38bdf8",
    }));

  const rhsEquation =
    data.kpis.total_liabilities + data.kpis.total_equity + data.kpis.ledger_net_income;

  const financeBars: HorizontalBarItem[] = [
    {
      key: "assets",
      label: isAr ? "إجمالي الأصول" : "Total Assets",
      value: data.kpis.total_assets,
      displayValue: `${formatCompact(data.kpis.total_assets, locale)} EGP`,
      color: "#2dd4bf",
    },
    {
      key: "rhs",
      label: isAr
        ? "الالتزامات + حقوق الملكية + صافي الدخل"
        : "Liabilities + Equity + Net Income",
      value: rhsEquation,
      displayValue: `${formatCompact(rhsEquation, locale)} EGP`,
      color: "#38bdf8",
    },
    {
      key: "invoiced",
      label: isAr
        ? "إيرادات مفوترة (ليست تحصيلاً نقدياً)"
        : "Invoiced Revenue (not cash)",
      value: data.kpis.total_invoiced_revenue,
      displayValue: `${formatCompact(data.kpis.total_invoiced_revenue, locale)} EGP`,
      color: "#19b5a5",
    },
    {
      key: "actual_cost",
      label: isAr ? "التكلفة الفعلية للمشاريع" : "Actual Project Cost",
      value: data.kpis.total_actual_cost,
      displayValue: `${formatCompact(data.kpis.total_actual_cost, locale)} EGP`,
      color: "#f59e0b",
    },
  ];

  const movementBars: HorizontalBarItem[] = [...data.inventory_by_movement_type]
    .sort((a, b) => b.total_cost - a.total_cost)
    .map((m) => ({
      key: m.movement_type,
      label: labelStatus(m.movement_type),
      value: m.total_cost,
      displayValue: `${formatCompact(m.total_cost, locale)} EGP`,
      secondary: `(${m.count} ${isAr ? "حركة" : "tx"})`,
      color:
        m.movement_type === "receipt"
          ? "#2dd4bf"
          : m.movement_type === "issue"
            ? "#f59e0b"
            : "#38bdf8",
    }));

  const exportProjectsCsv = () => {
    const csv = buildCsv(
      [
        "Code",
        "Project",
        "Activity",
        "Status",
        "Currency",
        "Contract Value",
        "Planned Budget",
        "Invoiced",
        "Actual Cost",
        "Variance",
        "Gross Profit",
        "Physical Progress %",
      ],
      filteredProjects.map((p) => [
        p.project_code,
        p.project_name,
        p.activity,
        p.status,
        p.currency_code,
        p.contract_value,
        p.planned_budget,
        p.invoiced_revenue,
        p.actual_cost,
        p.budget_variance,
        p.gross_profit,
        p.progress_percent,
      ])
    );
    downloadCsv(`executive-projects-${data.company.code}.csv`, csv);
  };

  return (
    <ContentContainer>
      {/* A. Executive Header & Global Filters */}
      <PageHeader
        eyebrow={`${t.brandName} · ${data.company.code}`}
        title={isAr ? "الملخص التنفيذي" : "Executive Overview"}
        subtitle={
          isAr
            ? "موقف الأعمال التنفيذي عبر المشاريع والمالية والمشتريات وحركات المخزون استناداً إلى طبقة Gold."
            : "Executive business position across projects, finance, procurement, and inventory movements from the Gold warehouse."
        }
        actions={
          <div className="exec-header-controls">
            <select
              className="exec-select"
              aria-label={isAr ? "اختر الشركة" : "Select company"}
              value={selectedCompany}
              onChange={(e) => setSelectedCompany(e.target.value)}
            >
              {companyOptions.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} — {c.name_en} ({c.project_count})
                </option>
              ))}
            </select>
            <StatusBadge tone="ok">{t.snapshotNotice}</StatusBadge>
          </div>
        }
      />

      {/* B. Executive KPI Cards */}
      <section className="kpi-grid" aria-label={isAr ? "مؤشرات الأداء الرئيسية" : "Executive KPIs"}>
        <div
          className="kpi-card"
          title={
            isAr
              ? "مجموع العقود المفعلة والمكتملة والمعلقة والمعتمدة فقط (دون المسودات أو الملغاة)"
              : "Sum of active, completed, on_hold, and approved contracts (excludes draft/cancelled/quotations)"
          }
        >
          <div className="kpi-label">
            {isAr ? "إجمالي قيمة العقود" : "Total Contract Value"}
          </div>
          <div className="kpi-value positive">
            {formatCompact(data.kpis.total_contract_value, locale)} {projectCurrency}
          </div>
          <div className="kpi-sub">
            {formatMoney(data.kpis.total_contract_value, locale)} {projectCurrency} ·{" "}
            {isAr ? "عقود معتمدة" : "committed contracts"}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "المشاريع" : "Projects Portfolio"}</div>
          <div className="kpi-value">
            {data.kpis.active_projects ?? 0} / {data.kpis.total_projects}
          </div>
          <div className="kpi-sub">
            {isAr
              ? `نشطة / إجمالي · مكتملة: ${completedCount}`
              : `active / total · completed: ${completedCount}`}
          </div>
        </div>

        <div
          className="kpi-card"
          title={
            isAr
              ? "إجمالي الميزانيات المعتمدة مع الرجوع إلى الميزانية التقديرية عند غياب ميزانية معتمدة"
              : "Approved project budgets, falling back to estimated_budget where no approved budget exists"
          }
        >
          <div className="kpi-label">
            {isAr ? "الميزانية المخططة" : "Total Planned Budget"}
          </div>
          <div className="kpi-value">
            {formatCompact(data.kpis.total_planned_budget, locale)} {projectCurrency}
          </div>
          <div className="kpi-sub">
            {isAr ? "التكلفة الفعلية" : "Actual cost"}:{" "}
            {formatCompact(data.kpis.total_actual_cost, locale)} {projectCurrency}
          </div>
        </div>

        <div
          className="kpi-card"
          title={
            isAr
              ? "مجموع فواتير العملاء غير المسودة أو الملغاة — لا يمثل تحصيلاً نقدياً"
              : "Non-draft, non-cancelled customer invoices — does NOT represent cash collected"
          }
        >
          <div className="kpi-label">
            {isAr ? "الإيرادات المفوترة" : "Invoiced Revenue"}
          </div>
          <div className="kpi-value">
            {formatCompact(data.kpis.total_invoiced_revenue, locale)} EGP
          </div>
          <div className="kpi-sub">
            {isAr ? "فواتير مصدرة (ليست نقدية)" : "billed invoices (not cash)"}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">
            {isAr ? "صافي الدخل (الأستاذ العام)" : "Ledger Net Income"}
          </div>
          <div
            className={`kpi-value ${
              data.kpis.ledger_net_income >= 0 ? "positive" : "negative"
            }`}
          >
            {formatCompact(data.kpis.ledger_net_income, locale)} EGP
          </div>
          <div className="kpi-sub">
            {isAr ? "ميزان المراجعة" : "Trial Balance"}:{" "}
            {data.kpis.trial_balance_balanced
              ? isAr
                ? "متوازن"
                : "Balanced"
              : isAr
                ? "غير متوازن"
                : "Unbalanced"}
          </div>
        </div>

        <div
          className="kpi-card"
          title={
            isAr
              ? "أوامر الشراء غير الملغاة فقط"
              : "Non-cancelled purchase orders only; cancelled POs are separated"
          }
        >
          <div className="kpi-label">
            {isAr ? "قيمة المشتريات النشطة" : "Active Procurement Value"}
          </div>
          <div className="kpi-value">
            {formatCompact(data.kpis.total_po_amount, locale)} {poCurrency}
          </div>
          <div className="kpi-sub">
            {isAr
              ? `${procSplit.activeCount} نشط · ${procSplit.cancelledCount} ملغي`
              : `${procSplit.activeCount} active · ${procSplit.cancelledCount} cancelled`}
          </div>
        </div>

        <div
          className="kpi-card"
          title={
            isAr
              ? "إجمالي عدد حركات المخزون التراكمية (لا يمثل الرصيد الحالي بالمستودع)"
              : "Cumulative stock movement count from fact_inventory_movements (NOT current on-hand balance)"
          }
        >
          <div className="kpi-label">
            {isAr ? "حركات المخزون المسجلة" : "Stock Movements"}
          </div>
          <div className="kpi-value">{totalMovementsCount}</div>
          <div className="kpi-sub">
            {isAr
              ? `منها ${receiptMovementsCount} حركة استلام`
              : `incl. ${receiptMovementsCount} GRN receipts (cumulative)`}
          </div>
        </div>
      </section>

      {/* C. Business Performance Overview (Charts) */}
      <section className="exec-section">
        <SectionHeading
          title={isAr ? "نظرة عامة على أداء الأعمال" : "Business Performance Overview"}
          subtitle={
            isAr
              ? "توزيعات حقيقية من لقطة Gold الحالية بدون سلاسل زمنية أو بيانات مصطنعة."
              : "Live breakdowns from the current Gold snapshot — no fabricated time-series trends."
          }
        />
        <div className="exec-charts-grid">
          <DonutChart
            title={isAr ? "توزيع حالات المشاريع" : "Projects by Status"}
            subtitle={isAr ? "العدد وقيمة العقود المرتبطة" : "Count and committed contract value"}
            centerValue={data.kpis.total_projects}
            centerLabel={isAr ? "مشروع" : "Projects"}
            slices={projectDonutSlices}
            emptyLabel={isAr ? "لا توجد مشاريع لهذه الشركة" : "No projects for this company"}
          />
          <DonutChart
            title={isAr ? "توزيع حالات أوامر الشراء" : "Purchase Orders by Status"}
            subtitle={
              isAr
                ? "فصل الأوامر النشطة عن الملغاة"
                : "Active vs cancelled order lifecycle"
            }
            centerValue={data.kpis.po_count}
            centerLabel={isAr ? "أمر شراء" : "Orders"}
            slices={poDonutSlices}
            emptyLabel={
              isAr ? "لا توجد أوامر شراء لهذه الشركة" : "No purchase orders for this company"
            }
          />
          <HorizontalBarChart
            title={isAr ? "محفظة المشاريع (أعلى القيم)" : "Project Portfolio Breakdown"}
            subtitle={
              isAr
                ? "قيمة العقد المعتمد أو الميزانية التقديرية عند غياب العقد"
                : "Committed contract value (or planned budget where no contract exists)"
            }
            items={portfolioBars}
            emptyLabel={isAr ? "لا توجد بيانات مشاريع" : "No project portfolio data"}
          />
          <HorizontalBarChart
            title={isAr ? "الملخص المالي والمحاسبي" : "Financial Position Comparison"}
            subtitle={
              isAr
                ? "مقارنة الأصول، معادلة الميزانية، الفوترة، والتكلفة الفعلية"
                : "Assets vs accounting equation, billed revenue, and actual cost"
            }
            items={financeBars}
            emptyLabel={isAr ? "لا توجد قيود مالية" : "No financial ledger data"}
            footnote={
              isAr
                ? "الإيرادات المفوترة لا تساوي التحصيل النقدي؛ توازن ميزان المراجعة وحده لا يثبت الملاءة المالية الكاملة."
                : "Invoiced revenue is not cash collected. A balanced trial balance alone does not prove full financial health."
            }
          />
        </div>
      </section>

      {/* D. Project Portfolio Summary */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">
              {isAr ? "ملخص محفظة المشاريع" : "Project Portfolio Summary"}
            </h2>
            <p className="card-subtitle">
              {isAr
                ? "ملخص تنفيذي — التحليل التفصيلي للمشاريع مخطط للمرحلة 3."
                : "Executive snapshot — deeper project drill-downs are scheduled for Phase 3."}
            </p>
          </div>
          <div className="exec-table-controls">
            <input
              type="search"
              className="exec-input"
              placeholder={isAr ? "بحث بالكود أو الاسم..." : "Search code or name..."}
              value={projectSearch}
              onChange={(e) => setProjectSearch(e.target.value)}
            />
            <select
              className="exec-select"
              aria-label={isAr ? "تصفية حسب النشاط" : "Filter activity"}
              value={activityFilter}
              onChange={(e) => setActivityFilter(e.target.value as ActivityFilter)}
            >
              <option value="all">{isAr ? "كل الأنشطة" : "All Activities"}</option>
              <option value="contracting">{isAr ? "مقاولات" : "Contracting"}</option>
              <option value="development">{isAr ? "تطوير عقاري" : "Development"}</option>
            </select>
            <select
              className="exec-select"
              aria-label={isAr ? "تصفية حسب الحالة" : "Filter status"}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">{isAr ? "كل الحالات" : "All Statuses"}</option>
              {projectStatuses.map((s) => (
                <option key={s.status} value={s.status}>
                  {labelStatus(s.status)} ({s.count})
                </option>
              ))}
            </select>
            <button
              type="button"
              className="pill-btn"
              onClick={exportProjectsCsv}
              disabled={filteredProjects.length === 0}
            >
              {isAr ? "تصدير CSV" : "Export CSV"}
            </button>
          </div>
        </div>

        {filteredProjects.length === 0 ? (
          <EmptyState
            title={isAr ? "لا توجد مشاريع مطابقة" : "No matching projects"}
            description={
              isAr
                ? "عدّل معايير البحث أو اختر شركة أخرى."
                : "Adjust filters or select another company."
            }
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{isAr ? "المشروع" : "Project"}</th>
                  <th>{isAr ? "النشاط" : "Activity"}</th>
                  <th>{isAr ? "الحالة" : "Status"}</th>
                  <th className="num">{isAr ? "قيمة العقد" : "Contract Value"}</th>
                  <th className="num">{isAr ? "الميزانية المخططة" : "Planned Budget"}</th>
                  <th className="num">{isAr ? "التكلفة الفعلية" : "Actual Cost"}</th>
                  <th className="num">{isAr ? "الإنجاز الفعلي" : "Progress %"}</th>
                </tr>
              </thead>
              <tbody>
                {filteredProjects.map((p) => (
                  <tr key={p.project_id}>
                    <td>
                      <strong>{p.project_name}</strong>
                      <div className="kpi-sub">{p.project_code}</div>
                    </td>
                    <td>{labelStatus(p.activity)}</td>
                    <td>
                      <StatusBadge tone={statusTone(p.status)}>
                        {labelStatus(p.status)}
                      </StatusBadge>
                    </td>
                    <td className="num">
                      {formatMoney(p.contract_value, locale)} {p.currency_code}
                    </td>
                    <td className="num">
                      {formatMoney(p.planned_budget, locale)} {p.currency_code}
                    </td>
                    <td className="num">
                      {formatMoney(p.actual_cost, locale)} {p.currency_code}
                    </td>
                    <td className="num">{p.progress_percent}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* E. Financial Health Summary */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">
              {isAr ? "ملخص السلامة المالية" : "Financial Health Summary"}
            </h2>
            <p className="card-subtitle">
              {isAr
                ? "عملة الأساس للشركة — أرصدة الأستاذ العام المرحّلة والمعكوسة."
                : "Company base currency — posted and reversed general ledger balances."}
            </p>
          </div>
          <div className="meta-badges">
            <StatusBadge tone={data.kpis.trial_balance_balanced ? "ok" : "danger"}>
              {data.kpis.trial_balance_balanced
                ? isAr
                  ? "ميزان المراجعة متوازن"
                  : "Trial Balance Balanced"
                : isAr
                  ? "ميزان المراجعة غير متوازن"
                  : "TB Unbalanced"}
            </StatusBadge>
            <StatusBadge tone={data.kpis.balance_sheet_balanced ? "ok" : "danger"}>
              {data.kpis.balance_sheet_balanced
                ? isAr
                  ? "معادلة الميزانية صحيحة"
                  : "Balance Sheet Valid"
                : isAr
                  ? "خلل في معادلة الميزانية"
                  : "BS Mismatch"}
            </StatusBadge>
          </div>
        </div>

        <div className="equation-box">
          <div className="eq-card">
            <div className="kpi-label">{isAr ? "إجمالي المدين" : "Total Debit"}</div>
            <div className="exec-eq-val">
              {formatMoney(data.kpis.trial_balance_debit, locale)} EGP
            </div>
          </div>
          <div className="eq-card">
            <div className="kpi-label">{isAr ? "إجمالي الدائن" : "Total Credit"}</div>
            <div className="exec-eq-val">
              {formatMoney(data.kpis.trial_balance_credit, locale)} EGP
            </div>
          </div>
          <div className="eq-card">
            <div className="kpi-label">{isAr ? "المصروفات (الأستاذ)" : "Ledger Expenses"}</div>
            <div className="exec-eq-val">
              {formatMoney(data.kpis.ledger_expenses ?? 0, locale)} EGP
            </div>
          </div>
          <div className="eq-card">
            <div className="kpi-label">{isAr ? "صافي الدخل" : "Ledger Net Income"}</div>
            <div
              className={`exec-eq-val ${
                data.kpis.ledger_net_income >= 0 ? "positive" : "negative"
              }`}
            >
              {formatMoney(data.kpis.ledger_net_income, locale)} EGP
            </div>
          </div>
        </div>
        <p className="exec-disclaimer">
          {isAr
            ? "ملاحظة: الإيرادات المفوترة لا تمثل تحصيلاً نقدياً، وتوازن ميزان المراجعة وحده لا يغني عن تحليل التدفقات النقدية والمخصصات."
            : "Disclosure: Invoiced revenue does not represent cash collected. A balanced trial balance confirms double-entry integrity only, not full financial health."}
        </p>
      </section>

      {/* F. Procurement & Materials Summary */}
      <section className="exec-two-col">
        <article className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">
                {isAr ? "ملخص المشتريات والموردين" : "Procurement & Suppliers"}
              </h2>
              <p className="card-subtitle">
                {isAr
                  ? "فصل الالتزامات النشطة عن الأوامر الملغاة حسب العملة."
                  : "Active commitments separated from cancelled POs by currency."}
              </p>
            </div>
          </div>

          <div className="equation-box">
            <div className="eq-card">
              <div className="kpi-label">{isAr ? "أوامر نشطة" : "Active PO Value"}</div>
              <div className="exec-eq-val positive">
                {formatMoney(data.kpis.total_po_amount, locale)} {poCurrency}
              </div>
              <div className="kpi-sub">
                {procSplit.activeCount} {isAr ? "أمر" : "orders"}
              </div>
            </div>
            <div className="eq-card">
              <div className="kpi-label">{isAr ? "أوامر ملغاة" : "Cancelled PO Value"}</div>
              <div className="exec-eq-val negative">
                {formatMoney(data.kpis.cancelled_po_amount ?? 0, locale)} {poCurrency}
              </div>
              <div className="kpi-sub">
                {procSplit.cancelledCount} {isAr ? "أمر (مستبعدة)" : "orders (excluded)"}
              </div>
            </div>
          </div>

          {(data.suppliers ?? []).length === 0 ? (
            <p className="card-subtitle">
              {isAr ? "لا توجد بيانات موردين." : "No supplier records available."}
            </p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>{isAr ? "المورد" : "Supplier"}</th>
                    <th className="num">{isAr ? "نشط" : "Active"}</th>
                    <th className="num">{isAr ? "ملغي" : "Cancelled"}</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.suppliers ?? []).slice(0, 6).map((sup) => (
                    <tr key={`${sup.supplier_name}-${sup.currency_code}`}>
                      <td>
                        <strong>{sup.supplier_name}</strong>
                        <div className="kpi-sub">
                          {sup.po_count} PO · {sup.currency_code}
                        </div>
                      </td>
                      <td className="num positive">
                        {formatMoney(sup.active_amount, locale)} {sup.currency_code}
                      </td>
                      <td className="num negative">
                        {sup.cancelled_amount > 0
                          ? `${formatMoney(sup.cancelled_amount, locale)} ${sup.currency_code}`
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </article>

        <HorizontalBarChart
          title={isAr ? "حركات المخزون التراكمية" : "Cumulative Inventory Movements"}
          subtitle={
            isAr
              ? "إجمالي تكلفة الحركات حسب النوع (ليس رصيد المخزون المتاح حالياً)"
              : "Cumulative movement cost by type (NOT current on-hand stock balance)"
          }
          items={movementBars}
          emptyLabel={
            isAr ? "لا توجد حركات مخزون لهذه الشركة" : "No stock movements for this company"
          }
          footnote={
            isAr
              ? "ملاحظة: طبقة Gold تحتوي على حركات المخزون التراكمية فقط. عدد المستودعات وقيمة المخزون المتاح غير مدعومين حالياً."
              : "Note: Gold currently provides cumulative movements only. Warehouse count and current on-hand inventory value are not yet modeled."
          }
        />
      </section>

      {/* G. Data Reliability & Snapshot Status */}
      <section className="exec-reliability-bar" aria-label={isAr ? "موثوقية البيانات" : "Data Reliability"}>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "حالة خط البيانات" : "Pipeline Status"}</span>
          <StatusBadge tone={pm?.status === "success" ? "ok" : "warn"}>
            {pm ? pm.status.toUpperCase() : "UNKNOWN"}
          </StatusBadge>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "فحوصات جودة البيانات" : "DQ Checks"}</span>
          <strong>
            {pm ? `${pm.passed_checks}/${pm.total_checks} ${pm.dq_passed ? "PASS" : "FAIL"}` : "—"}
          </strong>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "نمط التحديث" : "Snapshot Mode"}</span>
          <strong>{snapshot.refresh_mode ?? pm?.refresh_mode ?? "periodic_snapshot"}</strong>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "تاريخ آخر لقطة" : "Last Snapshot"}</span>
          <strong>{formatTimestamp(snapshot.generated_at, locale)}</strong>
        </div>
        <div className="exec-reliability-item">
          <span className="kpi-label">{isAr ? "نطاق الشركة" : "Company Scope"}</span>
          <strong>{data.company.code}</strong>
        </div>
      </section>
    </ContentContainer>
  );
}
