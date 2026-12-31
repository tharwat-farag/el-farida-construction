"use client";

import { useMemo, useState } from "react";
import {
  buildCsv,
  countProjectsByStatus,
  filterProjects,
  getAvailableCompanies,
  getCompanyAnalytics,
  getPrimaryCurrency,
  resolveDefaultCompanyCode,
  sortProjects,
  type ProjectSortField,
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
import {
  downloadCsv,
  formatCompact,
  formatMoney,
  statusTone,
  translateDomainLabel,
} from "@/components/executive/format";
import type { GoldSnapshot } from "@/types/gold";

type ActivityFilter = "all" | "contracting" | "development";

const STATUS_COLORS: Record<string, string> = {
  in_progress: "#38bdf8",
  completed: "#2dd4bf",
  on_hold: "#f59e0b",
  planned: "#a78bfa",
  cancelled: "#f43f5e",
};

export default function ProjectsAnalyticsView({ snapshot }: { snapshot: GoldSnapshot }) {
  const { locale, t } = useI18n();
  const isAr = locale === "ar";
  const companyOptions = useMemo(() => getAvailableCompanies(snapshot), [snapshot]);

  const [selectedCompany, setSelectedCompany] = useState<string>(() =>
    resolveDefaultCompanyCode(snapshot)
  );
  const [activityFilter, setActivityFilter] = useState<ActivityFilter>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [search, setSearch] = useState<string>("");
  const [sortField, setSortField] = useState<ProjectSortField>("contract_value");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const data = useMemo(
    () => getCompanyAnalytics(snapshot, selectedCompany),
    [snapshot, selectedCompany]
  );

  if (!data) {
    return (
      <ContentContainer>
        <EmptyState
          title={isAr ? "بيانات الشركة غير متاحة" : "Company dataset unavailable"}
          description={selectedCompany}
        />
      </ContentContainer>
    );
  }

  const ccy = getPrimaryCurrency(data.projects, "EGP");
  const statusCounts = countProjectsByStatus(data.projects);
  const getCount = (st: string) =>
    statusCounts.find((s) => s.status === st)?.count ?? 0;

  const filtered = sortProjects(
    filterProjects(data.projects, {
      activity: activityFilter,
      status: statusFilter,
      search,
    }),
    sortField,
    sortDir
  );

  const donutSlices: DonutSlice[] = statusCounts.map((s) => ({
    key: s.status,
    label: translateDomainLabel(s.status, isAr),
    value: s.count,
    color: STATUS_COLORS[s.status] ?? "#64748b",
    detail:
      s.amount > 0 ? `${formatCompact(s.amount, locale)} ${ccy}` : undefined,
  }));

  const contractBars: HorizontalBarItem[] = [...data.projects]
    .sort((a, b) => b.contract_value - a.contract_value)
    .filter((p) => p.contract_value > 0)
    .map((p) => ({
      key: p.project_id,
      label: `${p.project_code} — ${p.project_name}`,
      value: p.contract_value,
      displayValue: `${formatCompact(p.contract_value, locale)} ${p.currency_code}`,
      color: "#2dd4bf",
    }));

  const progressBars: HorizontalBarItem[] = [...data.projects]
    .sort((a, b) => b.progress_percent - a.progress_percent)
    .map((p) => ({
      key: `${p.project_id}-prog`,
      label: `${p.project_code} — ${p.project_name}`,
      value: p.progress_percent,
      displayValue: `${p.progress_percent}%`,
      secondary: `(${translateDomainLabel(p.status, isAr)})`,
      color: p.status === "completed" ? "#2dd4bf" : "#38bdf8",
    }));

  const budgetVsActualBars: HorizontalBarItem[] = [...data.projects]
    .sort((a, b) => b.actual_cost - a.actual_cost || b.planned_budget - a.planned_budget)
    .slice(0, 6)
    .flatMap((p) => [
      {
        key: `${p.project_id}-b`,
        label: `${p.project_code} — ${isAr ? "الميزانية" : "Planned Budget"}`,
        value: p.planned_budget,
        displayValue: `${formatCompact(p.planned_budget, locale)} ${p.currency_code}`,
        color: "#38bdf8",
      },
      {
        key: `${p.project_id}-a`,
        label: `${p.project_code} — ${isAr ? "التكلفة الفعلية" : "Actual Cost"}`,
        value: p.actual_cost,
        displayValue: `${formatCompact(p.actual_cost, locale)} ${p.currency_code}`,
        color: p.actual_cost > 0 ? "#f59e0b" : "#475569",
      },
    ]);

  const exportCsv = () => {
    const csv = buildCsv(
      [
        "Code",
        "Project",
        "Activity",
        "Status",
        "Currency",
        "Contract Value",
        "Planned Budget",
        "Billed Costs",
        "Direct Expenses",
        "Material Consumed",
        "Actual Cost",
        "Budget Variance",
        "Physical Progress %",
      ],
      filtered.map((p) => [
        p.project_code,
        p.project_name,
        p.activity,
        p.status,
        p.currency_code,
        p.contract_value,
        p.planned_budget,
        p.billed_costs,
        p.direct_expenses,
        p.material_consumed_cost,
        p.actual_cost,
        p.budget_variance,
        p.progress_percent,
      ])
    );
    downloadCsv(`projects-analytics-${data.company.code}.csv`, csv);
  };

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={`${t.brandName} · ${data.company.code}`}
        title={isAr ? "تحليلات المشاريع" : "Project Analytics"}
        subtitle={
          isAr
            ? "تحليل محفظة مشاريع المقاولات والتطوير العقاري من جدول fact_project_finance."
            : "Portfolio analysis across contracting and development projects sourced from fact_project_finance."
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

      {/* KPI Grid */}
      <section className="kpi-grid" aria-label="Project KPIs">
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "إجمالي المشاريع" : "Total Projects"}</div>
          <div className="kpi-value">{data.kpis.total_projects}</div>
          <div className="kpi-sub">
            {isAr
              ? `معلق: ${getCount("on_hold")} · ملغي: ${getCount("cancelled")}`
              : `on hold: ${getCount("on_hold")} · cancelled: ${getCount("cancelled")}`}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "مشاريع نشطة" : "Active Projects"}</div>
          <div className="kpi-value positive">{getCount("in_progress")}</div>
          <div className="kpi-sub">
            {isAr ? `مكتملة: ${getCount("completed")}` : `completed: ${getCount("completed")}`}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "قيمة العقود المعتمدة" : "Total Contract Value"}</div>
          <div className="kpi-value positive">
            {formatCompact(data.kpis.total_contract_value, locale)} {ccy}
          </div>
          <div className="kpi-sub">
            {formatMoney(data.kpis.total_contract_value, locale)} {ccy}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "الميزانية المخططة" : "Total Planned Budget"}</div>
          <div className="kpi-value">
            {formatCompact(data.kpis.total_planned_budget, locale)} {ccy}
          </div>
          <div className="kpi-sub">
            {isAr ? "التكلفة الفعلية" : "Actual cost"}:{" "}
            {formatCompact(data.kpis.total_actual_cost, locale)} {ccy}
          </div>
        </div>
      </section>

      {/* Charts */}
      <section className="exec-section">
        <SectionHeading
          title={isAr ? "توزيعات ومقارنات المشاريع" : "Portfolio Visualizations"}
          subtitle={
            isAr
              ? "القيم الصفرية في التكلفة الفعلية تعني عدم وجود فواتير أو مصروفات أو صرف مواد مسجل للمشروع في لقطة Gold."
              : "Zero actual cost reflects projects with no recorded supplier bills, direct expenses, or material issues in Gold."
          }
        />
        <div className="exec-charts-grid">
          <DonutChart
            title={isAr ? "المشاريع حسب الحالة" : "Projects by Status"}
            subtitle={isAr ? "عدد المشاريع وقيمة العقود" : "Project count and committed contract value"}
            centerValue={data.kpis.total_projects}
            centerLabel={isAr ? "مشروع" : "Projects"}
            slices={donutSlices}
            emptyLabel={isAr ? "لا توجد مشاريع" : "No projects for this company"}
          />
          <HorizontalBarChart
            title={isAr ? "قيمة العقود لكل مشروع" : "Contract Value by Project"}
            subtitle={isAr ? "المشاريع ذات العقود المعتمدة فقط" : "Projects with committed customer contracts only"}
            items={contractBars}
            emptyLabel={isAr ? "لا توجد عقود معتمدة" : "No committed contracts"}
          />
          <HorizontalBarChart
            title={isAr ? "مقارنة نسب الإنجاز الفعلي" : "Physical Progress Comparison"}
            subtitle={
              isAr
                ? "نسبة الإنجاز الميداني لكل مشروع (ليست نسبة الصرف المالي)"
                : "Per-project physical completion % (distinct from financial % spent)"
            }
            items={progressBars}
            emptyLabel={isAr ? "لا توجد بيانات إنجاز" : "No project progress data"}
          />
          <HorizontalBarChart
            title={isAr ? "الميزانية المخططة مقابل التكلفة الفعلية" : "Planned Budget vs Actual Cost"}
            subtitle={isAr ? "أعلى 6 مشاريع حسب التكلفة الفعلية والميزانية" : "Top 6 projects ordered by actual cost & budget"}
            items={budgetVsActualBars}
            emptyLabel={isAr ? "لا توجد بيانات ميزانية" : "No budget or cost data"}
          />
        </div>
      </section>

      {/* Full Project Table */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{isAr ? "جدول المشاريع الكامل" : "Project Portfolio Table"}</h2>
            <p className="card-subtitle">
              {isAr
                ? "التكلفة الفعلية = فواتير الموردين + المصروفات المباشرة + المواد المستهلكة."
                : "Actual Cost = Billed Costs + Direct Expenses + Material Consumed Cost."}
            </p>
          </div>
          <div className="exec-table-controls">
            <input
              type="search"
              className="exec-input"
              placeholder={isAr ? "بحث بالاسم أو الكود..." : "Search code or name..."}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select
              className="exec-select"
              aria-label={isAr ? "تصفية النشاط" : "Filter activity"}
              value={activityFilter}
              onChange={(e) => setActivityFilter(e.target.value as ActivityFilter)}
            >
              <option value="all">{isAr ? "كل الأنشطة" : "All Activities"}</option>
              <option value="contracting">{isAr ? "مقاولات" : "Contracting"}</option>
              <option value="development">{isAr ? "تطوير عقاري" : "Development"}</option>
            </select>
            <select
              className="exec-select"
              aria-label={isAr ? "تصفية الحالة" : "Filter status"}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">{isAr ? "كل الحالات" : "All Statuses"}</option>
              {statusCounts.map((s) => (
                <option key={s.status} value={s.status}>
                  {translateDomainLabel(s.status, isAr)} ({s.count})
                </option>
              ))}
            </select>
            <select
              className="exec-select"
              aria-label={isAr ? "ترتيب حسب" : "Sort by"}
              value={sortField}
              onChange={(e) => setSortField(e.target.value as ProjectSortField)}
            >
              <option value="contract_value">{isAr ? "قيمة العقد" : "Sort: Contract"}</option>
              <option value="planned_budget">{isAr ? "الميزانية" : "Sort: Budget"}</option>
              <option value="actual_cost">{isAr ? "التكلفة الفعلية" : "Sort: Actual Cost"}</option>
              <option value="progress_percent">{isAr ? "الإنجاز %" : "Sort: Progress %"}</option>
              <option value="project_code">{isAr ? "كود المشروع" : "Sort: Code"}</option>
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
              onClick={exportCsv}
              disabled={filtered.length === 0}
            >
              {isAr ? "تصدير CSV" : "Export CSV"}
            </button>
          </div>
        </div>

        {filtered.length === 0 ? (
          <EmptyState
            title={isAr ? "لا توجد نتائج مطابقة" : "No matching projects"}
            description={isAr ? "عدّل الفلاتر أو اختر شركة أخرى." : "Adjust filters or select another company."}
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
                  <th className="num">{isAr ? "الإنجاز %" : "Progress %"}</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((p) => (
                  <tr key={p.project_id}>
                    <td>
                      <strong>{p.project_name}</strong>
                      <div className="kpi-sub">{p.project_code}</div>
                    </td>
                    <td>{translateDomainLabel(p.activity, isAr)}</td>
                    <td>
                      <StatusBadge tone={statusTone(p.status)}>
                        {translateDomainLabel(p.status, isAr)}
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
    </ContentContainer>
  );
}
