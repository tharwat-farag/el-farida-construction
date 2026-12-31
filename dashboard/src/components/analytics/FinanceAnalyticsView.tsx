"use client";

import { useMemo, useState } from "react";
import {
  buildCsv,
  getAvailableCompanies,
  getCompanyAnalytics,
  resolveDefaultCompanyCode,
  summarizeAccountsByCategory,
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
  HorizontalBarChart,
  type HorizontalBarItem,
} from "@/components/executive/ExecutiveCharts";
import {
  downloadCsv,
  formatCompact,
  formatMoney,
  translateDomainLabel,
} from "@/components/executive/format";
import type { GoldSnapshot } from "@/types/gold";

export default function FinanceAnalyticsView({ snapshot }: { snapshot: GoldSnapshot }) {
  const { locale, t } = useI18n();
  const isAr = locale === "ar";
  const companyOptions = useMemo(() => getAvailableCompanies(snapshot), [snapshot]);

  const [selectedCompany, setSelectedCompany] = useState<string>(() =>
    resolveDefaultCompanyCode(snapshot)
  );
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [search, setSearch] = useState<string>("");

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

  const rhsEquation =
    data.kpis.total_liabilities + data.kpis.total_equity + data.kpis.ledger_net_income;
  const categorySummary = summarizeAccountsByCategory(data.trial_balance);
  const q = search.trim().toLowerCase();

  const filteredTb = data.trial_balance.filter((r) => {
    if (
      categoryFilter !== "all" &&
      r.account_category.toLowerCase() !== categoryFilter
    ) {
      return false;
    }
    if (q) {
      const hay = `${r.account_code} ${r.account_name_en} ${r.account_name_ar}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const positionBars: HorizontalBarItem[] = [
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
      key: "equity",
      label: isAr ? "حقوق الملكية" : "Total Equity",
      value: data.kpis.total_equity,
      displayValue: `${formatCompact(data.kpis.total_equity, locale)} EGP`,
      color: "#19b5a5",
    },
    {
      key: "liabilities",
      label: isAr ? "الالتزامات" : "Total Liabilities",
      value: data.kpis.total_liabilities,
      displayValue: `${formatCompact(data.kpis.total_liabilities, locale)} EGP`,
      color: "#f59e0b",
    },
  ];

  const revExpBars: HorizontalBarItem[] = [
    {
      key: "invoiced",
      label: isAr
        ? "إيرادات مفوترة (ليست نقدية)"
        : "Invoiced Revenue (not cash)",
      value: data.kpis.total_invoiced_revenue,
      displayValue: `${formatCompact(data.kpis.total_invoiced_revenue, locale)} EGP`,
      color: "#2dd4bf",
    },
    {
      key: "ledger_rev",
      label: isAr ? "إيرادات الأستاذ العام" : "Ledger Revenue",
      value: data.kpis.ledger_revenue ?? 0,
      displayValue: `${formatCompact(data.kpis.ledger_revenue ?? 0, locale)} EGP`,
      color: "#38bdf8",
    },
    {
      key: "ledger_exp",
      label: isAr ? "مصروفات الأستاذ العام" : "Ledger Expenses",
      value: data.kpis.ledger_expenses ?? 0,
      displayValue: `${formatCompact(data.kpis.ledger_expenses ?? 0, locale)} EGP`,
      color: "#f43f5e",
    },
    {
      key: "net_inc",
      label: isAr ? "صافي الدخل (الأستاذ العام)" : "Ledger Net Income",
      value: data.kpis.ledger_net_income,
      displayValue: `${formatCompact(data.kpis.ledger_net_income, locale)} EGP`,
      color: data.kpis.ledger_net_income >= 0 ? "#19b5a5" : "#f43f5e",
    },
  ];

  const accountBars: HorizontalBarItem[] = data.trial_balance.map((r) => ({
    key: r.account_code,
    label: `${r.account_code} — ${isAr && r.account_name_ar ? r.account_name_ar : r.account_name_en}`,
    value: Math.abs(r.balance),
    displayValue: `${formatCompact(r.balance, locale)} EGP`,
    secondary: `(${translateDomainLabel(r.account_category, isAr)})`,
    color: r.balance >= 0 ? "#2dd4bf" : "#f59e0b",
  }));

  const exportCsv = () => {
    const csv = buildCsv(
      ["Account Code", "Name EN", "Name AR", "Category", "Total Debit", "Total Credit", "Balance"],
      filteredTb.map((r) => [
        r.account_code,
        r.account_name_en,
        r.account_name_ar,
        r.account_category,
        r.total_debit,
        r.total_credit,
        r.balance,
      ])
    );
    downloadCsv(`trial-balance-${data.company.code}.csv`, csv);
  };

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={`${t.brandName} · ${data.company.code}`}
        title={isAr ? "التحليلات المالية" : "Financial Analytics"}
        subtitle={
          isAr
            ? "أرصدة الأستاذ العام وميزان المراجعة ومعادلة المركز المالي من fact_journal_lines."
            : "General ledger balances, trial balance checks, and financial position sourced from fact_journal_lines."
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
            <StatusBadge tone={data.kpis.trial_balance_balanced ? "ok" : "danger"}>
              {data.kpis.trial_balance_balanced
                ? isAr
                  ? "ميزان المراجعة متوازن"
                  : "TB Balanced"
                : isAr
                  ? "ميزان المراجعة غير متوازن"
                  : "TB Unbalanced"}
            </StatusBadge>
          </div>
        }
      />

      <p className="exec-disclaimer" style={{ marginBottom: 20 }}>
        {isAr
          ? "إفصاح محاسبي: الإيرادات المفوترة لا تعني تحصيلاً نقدياً. توازن ميزان المراجعة يؤكد سلامة القيد المزدوج فقط ولا يثبت وحده الملاءة المالية أو التدفقات النقدية."
          : "Accounting disclosure: Invoiced revenue is not cash collected. A balanced trial balance confirms double-entry integrity only — cash flow, receivables aging, and payables are not currently modeled in Gold."}
      </p>

      {/* KPI Grid */}
      <section className="kpi-grid" aria-label="Financial KPIs">
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "الإيرادات المفوترة" : "Invoiced Revenue"}</div>
          <div className="kpi-value positive">
            {formatCompact(data.kpis.total_invoiced_revenue, locale)} EGP
          </div>
          <div className="kpi-sub">
            {isAr ? "فواتير مصدرة (ليست نقدية)" : "billed invoices (not cash)"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "مصروفات الأستاذ" : "Ledger Expenses"}</div>
          <div className="kpi-value">
            {formatCompact(data.kpis.ledger_expenses ?? 0, locale)} EGP
          </div>
          <div className="kpi-sub">
            {formatMoney(data.kpis.ledger_expenses ?? 0, locale)} EGP
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "صافي الدخل (الأستاذ)" : "Ledger Net Income"}</div>
          <div className={`kpi-value ${data.kpis.ledger_net_income >= 0 ? "positive" : "negative"}`}>
            {formatCompact(data.kpis.ledger_net_income, locale)} EGP
          </div>
          <div className="kpi-sub">
            {formatMoney(data.kpis.ledger_net_income, locale)} EGP
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "إجمالي الأصول" : "Total Assets"}</div>
          <div className="kpi-value">
            {formatCompact(data.kpis.total_assets, locale)} EGP
          </div>
          <div className="kpi-sub">
            {data.kpis.balance_sheet_balanced
              ? isAr
                ? "معادلة الميزانية صحيحة"
                : "Balance Sheet Valid"
              : isAr
                ? "خلل بالمعادلة"
                : "BS Mismatch"}
          </div>
        </div>
      </section>

      {/* Equation Summary */}
      <section className="equation-box">
        <div className="eq-card">
          <div className="kpi-label">{isAr ? "إجمالي المدين" : "Total Debit"}</div>
          <div className="exec-eq-val">{formatMoney(data.kpis.trial_balance_debit, locale)} EGP</div>
        </div>
        <div className="eq-card">
          <div className="kpi-label">{isAr ? "إجمالي الدائن" : "Total Credit"}</div>
          <div className="exec-eq-val">{formatMoney(data.kpis.trial_balance_credit, locale)} EGP</div>
        </div>
        <div className="eq-card">
          <div className="kpi-label">{isAr ? "إجمالي الالتزامات" : "Total Liabilities"}</div>
          <div className="exec-eq-val">{formatMoney(data.kpis.total_liabilities, locale)} EGP</div>
        </div>
        <div className="eq-card">
          <div className="kpi-label">{isAr ? "حقوق الملكية" : "Total Equity"}</div>
          <div className="exec-eq-val">{formatMoney(data.kpis.total_equity, locale)} EGP</div>
        </div>
      </section>

      {/* Charts */}
      <section className="exec-section">
        <SectionHeading
          title={isAr ? "المركز المالي والأداء" : "Financial Position & Comparison"}
          subtitle={isAr ? "بعملة الأساس للشركة — دون سلاسل زمنية أو أرباح مفترضة." : "Company base currency — no fabricated cash flow or profit trends."}
        />
        <div className="exec-charts-grid">
          <HorizontalBarChart
            title={isAr ? "الأصول مقابل الالتزامات وحقوق الملكية" : "Assets vs Liabilities & Equity"}
            subtitle={isAr ? "التحقق من معادلة الميزانية" : "Balance sheet equation verification"}
            items={positionBars}
            emptyLabel={isAr ? "لا توجد أرصدة" : "No balance sheet data"}
          />
          <HorizontalBarChart
            title={isAr ? "الإيرادات والمصروفات وصافي الدخل" : "Revenue & Expense Comparison"}
            subtitle={isAr ? "الفوترة مقابل قيود الأستاذ العام" : "Invoiced billing vs posted general ledger"}
            items={revExpBars}
            emptyLabel={isAr ? "لا توجد بيانات" : "No revenue or expense data"}
          />
        </div>
      </section>

      <section className="exec-section">
        <HorizontalBarChart
          title={isAr ? "توزيع أرصدة الحسابات" : "Account Balance Distribution"}
          subtitle={isAr ? "حسب القيمة المطلقة للرصيد" : "By absolute ledger balance from Trial Balance"}
          items={accountBars}
          emptyLabel={isAr ? "لا توجد حسابات مرحلة" : "No posted ledger accounts for this company"}
        />
      </section>

      {/* Trial Balance Table */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{isAr ? "ميزان المراجعة" : "Trial Balance Summary"}</h2>
            <p className="card-subtitle">
              {isAr
                ? "يشمل القيود المرحّلة والمعكوسة لصافي دقيق."
                : "Includes posted and reversed entries so reversal pairs net accurately."}
            </p>
          </div>
          <div className="exec-table-controls">
            <input
              type="search"
              className="exec-input"
              placeholder={isAr ? "بحث برقم الحساب أو الاسم..." : "Search account code or name..."}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select
              className="exec-select"
              aria-label={isAr ? "تصفية الفئة" : "Filter category"}
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              <option value="all">{isAr ? "كل الفئات" : "All Categories"}</option>
              {categorySummary.map((cat) => (
                <option key={cat.category} value={cat.category}>
                  {translateDomainLabel(cat.category, isAr)} ({cat.count})
                </option>
              ))}
            </select>
            <button
              type="button"
              className="pill-btn"
              onClick={exportCsv}
              disabled={filteredTb.length === 0}
            >
              {isAr ? "تصدير CSV" : "Export CSV"}
            </button>
          </div>
        </div>

        {filteredTb.length === 0 ? (
          <EmptyState
            title={isAr ? "لا توجد قيود مطابقة" : "No matching ledger accounts"}
            description={isAr ? "عدّل البحث أو اختر شركة أخرى." : "Adjust filters or select another company."}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{isAr ? "كود الحساب" : "Code"}</th>
                  <th>{isAr ? "اسم الحساب" : "Account Name"}</th>
                  <th>{isAr ? "الفئة" : "Category"}</th>
                  <th className="num">{isAr ? "إجمالي المدين" : "Total Debit"}</th>
                  <th className="num">{isAr ? "إجمالي الدائن" : "Total Credit"}</th>
                  <th className="num">{isAr ? "الرصيد" : "Balance"}</th>
                </tr>
              </thead>
              <tbody>
                {filteredTb.map((r) => (
                  <tr key={r.account_code}>
                    <td><strong>{r.account_code}</strong></td>
                    <td>{isAr && r.account_name_ar ? r.account_name_ar : r.account_name_en}</td>
                    <td>{translateDomainLabel(r.account_category, isAr)}</td>
                    <td className="num">{formatMoney(r.total_debit, locale)}</td>
                    <td className="num">{formatMoney(r.total_credit, locale)}</td>
                    <td className={`num ${r.balance < 0 ? "negative" : ""}`}>
                      {formatMoney(r.balance, locale)}
                    </td>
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
