"use client";

import { useMemo, useState } from "react";
import {
  buildCsv,
  getAvailableCompanies,
  getCompanyAnalytics,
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
import {
  downloadCsv,
  formatCompact,
  formatMoney,
  translateDomainLabel,
} from "@/components/executive/format";
import type { GoldSnapshot } from "@/types/gold";

const MOVEMENT_COLORS: Record<string, string> = {
  receipt: "#2dd4bf",
  issue: "#f59e0b",
  transfer_in: "#38bdf8",
  transfer_out: "#a78bfa",
  adjustment_out: "#f43f5e",
  reversal: "#64748b",
};

export default function InventoryAnalyticsView({ snapshot }: { snapshot: GoldSnapshot }) {
  const { locale, t } = useI18n();
  const isAr = locale === "ar";
  const companyOptions = useMemo(() => getAvailableCompanies(snapshot), [snapshot]);

  const [selectedCompany, setSelectedCompany] = useState<string>(() =>
    resolveDefaultCompanyCode(snapshot)
  );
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

  const movements = data.inventory_by_movement_type;
  const materials = data.inventory_by_material ?? [];
  const totalMovements = movements.reduce((sum, m) => sum + m.count, 0);
  const receiptRow = movements.find((m) => m.movement_type === "receipt");
  const issueRow = movements.find((m) => m.movement_type === "issue");
  const totalMovementCost = movements.reduce((sum, m) => sum + m.total_cost, 0);

  const q = search.trim().toLowerCase();
  const filteredMaterials = materials.filter((m) =>
    q ? `${m.material_code} ${m.currency_code}`.toLowerCase().includes(q) : true
  );

  const countDonutSlices: DonutSlice[] = movements.map((m) => ({
    key: m.movement_type,
    label: translateDomainLabel(m.movement_type, isAr),
    value: m.count,
    color: MOVEMENT_COLORS[m.movement_type] ?? "#64748b",
    detail: `${formatCompact(m.total_cost, locale)} EGP`,
  }));

  const costBars: HorizontalBarItem[] = [...movements]
    .sort((a, b) => b.total_cost - a.total_cost)
    .map((m) => ({
      key: m.movement_type,
      label: translateDomainLabel(m.movement_type, isAr),
      value: m.total_cost,
      displayValue: `${formatCompact(m.total_cost, locale)} EGP`,
      secondary: `(${m.count} ${isAr ? "حركة" : "tx"})`,
      color: MOVEMENT_COLORS[m.movement_type] ?? "#38bdf8",
    }));

  const materialBars: HorizontalBarItem[] = [...materials]
    .sort((a, b) => b.total_cost - a.total_cost)
    .slice(0, 8)
    .map((m) => ({
      key: `${m.material_code}-${m.currency_code}`,
      label: m.material_code,
      value: m.total_cost,
      displayValue: `${formatCompact(m.total_cost, locale)} ${m.currency_code}`,
      secondary: `(${m.movement_count} ${isAr ? "حركة" : "tx"} · qty ${m.total_qty})`,
      color: "#2dd4bf",
    }));

  const exportCsv = () => {
    const csv = buildCsv(
      ["Material Code", "Currency", "Movement Count", "Cumulative Movement Qty", "Cumulative Movement Cost"],
      filteredMaterials.map((m) => [
        m.material_code,
        m.currency_code,
        m.movement_count,
        m.total_qty,
        m.total_cost,
      ])
    );
    downloadCsv(`inventory-movements-${data.company.code}.csv`, csv);
  };

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={`${t.brandName} · ${data.company.code}`}
        title={isAr ? "تحليلات المخزون" : "Inventory Analytics"}
        subtitle={
          isAr
            ? "تحليل حركات المخزون التراكمية من جدول fact_inventory_movements (وليس الرصيد الحالي بالمستودع)."
            : "Cumulative stock movement analysis sourced from fact_inventory_movements (NOT current on-hand stock balance)."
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
            <StatusBadge tone="warn">
              {isAr ? "حركات تراكمية فقط" : "Cumulative Movements Only"}
            </StatusBadge>
          </div>
        }
      />

      <p className="exec-disclaimer" style={{ marginBottom: 20 }}>
        {isAr
          ? "تنبيه هام: يحتوي نموذج Gold الحالي على حركات المخزون التراكمية فقط. الكمية المتاحة حالياً، قيمة المخزون الفعلي بالمستودع، وتوزيع المستودعات وحدود إعادة الطلب غير متوفرة حالياً ولا يتم تقديرها."
          : "Critical limitation: The Gold warehouse models cumulative stock movements only. Current on-hand stock quantity, current inventory value, warehouse-level balances, and reorder alerts are NOT supported and are not fabricated."}
      </p>

      {/* KPI Grid */}
      <section className="kpi-grid" aria-label="Inventory Movement KPIs">
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "إجمالي حركات المخزون" : "Cumulative Stock Movements"}</div>
          <div className="kpi-value">{totalMovements}</div>
          <div className="kpi-sub">
            {isAr ? "عدد الحركات المسجلة (تراكمي)" : "recorded transactions (cumulative)"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "حركات الاستلام (GRN)" : "GRN Receipt Movements"}</div>
          <div className="kpi-value positive">{receiptRow?.count ?? 0}</div>
          <div className="kpi-sub">
            {formatCompact(receiptRow?.total_cost ?? 0, locale)} EGP{" "}
            {isAr ? "(تراكمي)" : "(cumulative)"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "حركات الصرف للمواقع" : "Site Issue Movements"}</div>
          <div className="kpi-value">{issueRow?.count ?? 0}</div>
          <div className="kpi-sub">
            {formatCompact(issueRow?.total_cost ?? 0, locale)} EGP{" "}
            {isAr ? "(تراكمي)" : "(cumulative)"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "إجمالي تكلفة الحركات" : "Cumulative Movement Cost"}</div>
          <div className="kpi-value">{formatCompact(totalMovementCost, locale)} EGP</div>
          <div className="kpi-sub">
            {isAr ? "ليست قيمة الرصيد المتاح حالياً" : "NOT current on-hand valuation"}
          </div>
        </div>
      </section>

      {/* Charts */}
      <section className="exec-section">
        <SectionHeading
          title={isAr ? "توزيع حركات المخزون" : "Movement Breakdown Visualizations"}
          subtitle={
            isAr
              ? "مقارنة عدد وتكلفة الحركات حسب النوع وحسب كود المادة."
              : "Transaction counts and cumulative costs by movement type and material code."
          }
        />
        <div className="exec-charts-grid">
          <DonutChart
            title={isAr ? "الحركات حسب النوع (العدد)" : "Movements by Type (Count)"}
            subtitle={isAr ? "توزيع تراكمي للحركات" : "Cumulative movement type distribution"}
            centerValue={totalMovements}
            centerLabel={isAr ? "حركة" : "Movements"}
            slices={countDonutSlices}
            emptyLabel={isAr ? "لا توجد حركات مخزون" : "No stock movements for this company"}
          />
          <HorizontalBarChart
            title={isAr ? "تكلفة الحركات حسب النوع" : "Movement Cost by Type"}
            subtitle={isAr ? "ليست قيمة المخزون الحالي" : "Cumulative cost — not on-hand stock balance"}
            items={costBars}
            emptyLabel={isAr ? "لا توجد بيانات تكلفة" : "No movement cost data"}
          />
        </div>
      </section>

      <section className="exec-section">
        <HorizontalBarChart
          title={isAr ? "ملخص الحركات حسب المادة" : "Cumulative Movement Cost by Material"}
          subtitle={isAr ? "أعلى 8 مواد حسب إجمالي تكلفة الحركات" : "Top 8 material codes by cumulative movement cost"}
          items={materialBars}
          emptyLabel={isAr ? "لا توجد بيانات مواد" : "No material movement breakdown available"}
        />
      </section>

      {/* Material Movements Summary Table */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{isAr ? "ملخص حركات المواد" : "Material Movement Summary"}</h2>
            <p className="card-subtitle">
              {isAr
                ? "الكمية والتكلفة هنا تمثل إجمالي الحركات التراكمية (استلام + صرف + تحويلات) وليست الرصيد المتاح."
                : "Quantities and costs represent cumulative movement totals, NOT current available stock balance."}
            </p>
          </div>
          <div className="exec-table-controls">
            <input
              type="search"
              className="exec-input"
              placeholder={isAr ? "بحث بكود المادة..." : "Search material code..."}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button
              type="button"
              className="pill-btn"
              onClick={exportCsv}
              disabled={filteredMaterials.length === 0}
            >
              {isAr ? "تصدير CSV" : "Export CSV"}
            </button>
          </div>
        </div>

        {filteredMaterials.length === 0 ? (
          <EmptyState
            title={isAr ? "لا توجد مواد مطابقة" : "No matching material movements"}
            description={isAr ? "عدّل البحث أو اختر شركة أخرى." : "Adjust search or select another company."}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{isAr ? "كود المادة" : "Material Code"}</th>
                  <th>{isAr ? "العملة" : "Currency"}</th>
                  <th className="num">{isAr ? "عدد الحركات" : "Movements"}</th>
                  <th className="num">{isAr ? "الكمية التراكمية" : "Cumulative Qty"}</th>
                  <th className="num">{isAr ? "التكلفة التراكمية" : "Cumulative Cost"}</th>
                </tr>
              </thead>
              <tbody>
                {filteredMaterials.map((m) => (
                  <tr key={`${m.material_code}-${m.currency_code}`}>
                    <td><strong>{m.material_code}</strong></td>
                    <td>{m.currency_code}</td>
                    <td className="num">{m.movement_count}</td>
                    <td className="num">{m.total_qty}</td>
                    <td className="num">
                      {formatMoney(m.total_cost, locale)} {m.currency_code}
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
