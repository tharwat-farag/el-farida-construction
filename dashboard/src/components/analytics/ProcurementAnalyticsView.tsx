"use client";

import { useMemo, useState } from "react";
import {
  buildCsv,
  countPurchaseOrdersByStatus,
  filterPurchaseOrders,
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
import {
  downloadCsv,
  formatCompact,
  formatMoney,
  statusTone,
  translateDomainLabel,
} from "@/components/executive/format";
import type { GoldSnapshot } from "@/types/gold";

const STATUS_COLORS: Record<string, string> = {
  received: "#2dd4bf",
  partially_received: "#38bdf8",
  approved: "#19b5a5",
  draft: "#64748b",
  cancelled: "#f43f5e",
};

export default function ProcurementAnalyticsView({ snapshot }: { snapshot: GoldSnapshot }) {
  const { locale, t } = useI18n();
  const isAr = locale === "ar";
  const companyOptions = useMemo(() => getAvailableCompanies(snapshot), [snapshot]);

  const [selectedCompany, setSelectedCompany] = useState<string>(() =>
    resolveDefaultCompanyCode(snapshot)
  );
  const [statusFilter, setStatusFilter] = useState<string>("all");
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

  const poCurrency = getPrimaryCurrency(data.purchase_orders, "EGP");
  const statusCounts = countPurchaseOrdersByStatus(data.purchase_orders);
  const split = getProcurementSplit(data.purchase_orders);
  const getCount = (st: string) =>
    statusCounts.find((s) => s.status === st)?.count ?? 0;

  const filtered = filterPurchaseOrders(data.purchase_orders, {
    status: statusFilter,
    search,
  });

  const donutSlices: DonutSlice[] = statusCounts.map((s) => ({
    key: s.status,
    label: translateDomainLabel(s.status, isAr),
    value: s.count,
    color: STATUS_COLORS[s.status] ?? "#64748b",
    detail: `${formatCompact(s.amount, locale)} ${poCurrency}`,
  }));

  const supplierBars: HorizontalBarItem[] = (data.suppliers ?? [])
    .filter((s) => s.active_amount > 0)
    .sort((a, b) => b.active_amount - a.active_amount)
    .map((s) => ({
      key: `${s.supplier_name}-${s.currency_code}`,
      label: s.supplier_name,
      value: s.active_amount,
      displayValue: `${formatCompact(s.active_amount, locale)} ${s.currency_code}`,
      secondary: `(${s.po_count} PO)`,
      color: "#2dd4bf",
    }));

  const poValueBars: HorizontalBarItem[] = [...data.purchase_orders]
    .sort((a, b) => b.total_amount - a.total_amount)
    .map((po) => ({
      key: po.po_id,
      label: `${po.po_number} — ${po.supplier_name}`,
      value: po.total_amount,
      displayValue: `${formatCompact(po.total_amount, locale)} ${po.currency_code}`,
      secondary: `(${translateDomainLabel(po.status, isAr)})`,
      color: po.status.toLowerCase() === "cancelled" ? "#f43f5e" : "#38bdf8",
    }));

  const qtyBars: HorizontalBarItem[] = data.purchase_orders
    .filter((po) => po.status.toLowerCase() !== "cancelled" && po.ordered_qty > 0)
    .flatMap((po) => [
      {
        key: `${po.po_id}-ord`,
        label: `${po.po_number} — ${isAr ? "مطلوب" : "Ordered"}`,
        value: po.ordered_qty,
        displayValue: `${po.ordered_qty}`,
        color: "#38bdf8",
      },
      {
        key: `${po.po_id}-rec`,
        label: `${po.po_number} — ${isAr ? "مستلم" : "Received"} (${po.fulfillment_pct}%)`,
        value: po.received_qty,
        displayValue: `${po.received_qty}`,
        color: "#2dd4bf",
      },
    ]);

  const activeCurrencyEntries = Object.entries(split.activeByCurrency);
  const cancelledCurrencyEntries = Object.entries(split.cancelledByCurrency);

  const exportCsv = () => {
    const csv = buildCsv(
      [
        "PO Number",
        "Supplier",
        "Project",
        "Order Date",
        "Status",
        "Currency",
        "Total Amount",
        "Ordered Qty",
        "Received Qty",
        "Remaining Qty",
        "Fulfillment %",
      ],
      filtered.map((po) => [
        po.po_number,
        po.supplier_name,
        po.project_code,
        po.order_date,
        po.status,
        po.currency_code,
        po.total_amount,
        po.ordered_qty,
        po.received_qty,
        Math.max(0, Math.round((po.ordered_qty - po.received_qty) * 100) / 100),
        po.fulfillment_pct,
      ])
    );
    downloadCsv(`procurement-orders-${data.company.code}.csv`, csv);
  };

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={`${t.brandName} · ${data.company.code}`}
        title={isAr ? "تحليلات المشتريات" : "Procurement Analytics"}
        subtitle={
          isAr
            ? "دورة أوامر الشراء وإنفاق الموردين ونسب التوريد من fact_procurement_po."
            : "Purchase order lifecycle, supplier spend, and fulfillment sourced from fact_procurement_po."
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
                  {c.code} — {c.name_en} ({c.po_count} PO)
                </option>
              ))}
            </select>
            <StatusBadge tone="ok">{t.snapshotNotice}</StatusBadge>
          </div>
        }
      />

      {/* KPI Grid */}
      <section className="kpi-grid" aria-label="Procurement KPIs">
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "إجمالي أوامر الشراء" : "Total Purchase Orders"}</div>
          <div className="kpi-value">{data.kpis.po_count}</div>
          <div className="kpi-sub">
            {isAr
              ? `نشط: ${split.activeCount} · ملغي: ${split.cancelledCount}`
              : `active: ${split.activeCount} · cancelled: ${split.cancelledCount}`}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "حالات التنفيذ" : "Lifecycle Counts"}</div>
          <div className="kpi-value">
            {getCount("approved")} / {getCount("partially_received")} / {getCount("received")}
          </div>
          <div className="kpi-sub">
            {isAr
              ? "معتمد / مستلم جزئياً / مستلم"
              : "approved / partial / received"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "قيمة المشتريات النشطة" : "Active Procurement Value"}</div>
          <div className="kpi-value positive">
            {activeCurrencyEntries.length > 0
              ? activeCurrencyEntries
                  .map(([ccy, amt]) => `${formatCompact(amt, locale)} ${ccy}`)
                  .join(" | ")
              : `0.00 ${poCurrency}`}
          </div>
          <div className="kpi-sub">
            {isAr ? "مستبعد منها الأوامر الملغاة" : "excludes cancelled orders"}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{isAr ? "قيمة الأوامر الملغاة" : "Cancelled PO Value"}</div>
          <div className="kpi-value negative">
            {cancelledCurrencyEntries.length > 0
              ? cancelledCurrencyEntries
                  .map(([ccy, amt]) => `${formatCompact(amt, locale)} ${ccy}`)
                  .join(" | ")
              : `0.00 ${poCurrency}`}
          </div>
          <div className="kpi-sub">
            {isAr
              ? `الكميات المستلمة (نشط): ${split.receivedQtyTotal}`
              : `received qty (active): ${split.receivedQtyTotal}`}
          </div>
        </div>
      </section>

      {/* Charts */}
      <section className="exec-section">
        <SectionHeading
          title={isAr ? "تحليل أوامر الشراء والموردين" : "Procurement Visualizations"}
          subtitle={
            isAr
              ? "يتم فصل القيم الملغاة والعملات المختلفة بدقة دون أي أسعار صرف مفترضة."
              : "Cancelled orders and currencies are separated accurately without assumed FX rates."
          }
        />
        <div className="exec-charts-grid">
          <DonutChart
            title={isAr ? "أوامر الشراء حسب الحالة" : "Purchase Orders by Status"}
            subtitle={isAr ? "عدد الأوامر والقيمة المرتبطة" : "Order count and value by lifecycle status"}
            centerValue={data.kpis.po_count}
            centerLabel={isAr ? "أمر شراء" : "Orders"}
            slices={donutSlices}
            emptyLabel={isAr ? "لا توجد أوامر شراء" : "No purchase orders for this company"}
          />
          <HorizontalBarChart
            title={isAr ? "قيمة المشتريات النشطة حسب المورد" : "Active Spend by Supplier"}
            subtitle={isAr ? "مستبعد منها الأوامر الملغاة" : "Excludes cancelled purchase orders"}
            items={supplierBars}
            emptyLabel={isAr ? "لا توجد بيانات موردين" : "No active supplier spend"}
          />
          <HorizontalBarChart
            title={isAr ? "توزيع قيم أوامر الشراء" : "Purchase Order Value Distribution"}
            subtitle={isAr ? "باللون الأحمر: أوامر ملغاة" : "Red indicates cancelled (excluded from commitments)"}
            items={poValueBars}
            emptyLabel={isAr ? "لا توجد أوامر شراء" : "No purchase order data"}
          />
          <HorizontalBarChart
            title={isAr ? "الكميات المطلوبة مقابل المستلمة" : "Ordered vs Received Quantity"}
            subtitle={isAr ? "للأوامر النشطة فقط" : "Active purchase orders only"}
            items={qtyBars}
            emptyLabel={isAr ? "لا توجد كميات نشطة" : "No active ordered quantities"}
          />
        </div>
      </section>

      {/* PO Table */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{isAr ? "جدول أوامر الشراء" : "Purchase Orders Table"}</h2>
            <p className="card-subtitle">
              {isAr
                ? "الكمية المتبقية = المطلوبة - المستلمة (لغير الملغاة)."
                : "Remaining Qty = Ordered − Received (0 shown for cancelled orders)."}
            </p>
          </div>
          <div className="exec-table-controls">
            <input
              type="search"
              className="exec-input"
              placeholder={isAr ? "بحث برقم الأمر أو المورد..." : "Search PO, supplier, or project..."}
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
              {statusCounts.map((s) => (
                <option key={s.status} value={s.status}>
                  {translateDomainLabel(s.status, isAr)} ({s.count})
                </option>
              ))}
            </select>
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
            title={isAr ? "لا توجد أوامر مطابقة" : "No matching purchase orders"}
            description={isAr ? "عدّل الفلاتر أو اختر شركة أخرى." : "Adjust filters or select another company."}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{isAr ? "رقم الأمر" : "PO Number"}</th>
                  <th>{isAr ? "المورد" : "Supplier"}</th>
                  <th>{isAr ? "المشروع" : "Project"}</th>
                  <th>{isAr ? "الحالة" : "Status"}</th>
                  <th className="num">{isAr ? "الإجمالي" : "Total Value"}</th>
                  <th className="num">{isAr ? "المطلوب" : "Ordered"}</th>
                  <th className="num">{isAr ? "المستلم" : "Received"}</th>
                  <th className="num">{isAr ? "المتبقي" : "Remaining"}</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((po) => {
                  const isCancelled = po.status.toLowerCase() === "cancelled";
                  const remaining = isCancelled
                    ? 0
                    : Math.max(0, Math.round((po.ordered_qty - po.received_qty) * 100) / 100);
                  return (
                    <tr key={po.po_id}>
                      <td>
                        <strong>{po.po_number}</strong>
                        <div className="kpi-sub">{po.order_date}</div>
                      </td>
                      <td>{po.supplier_name}</td>
                      <td>{po.project_code}</td>
                      <td>
                        <StatusBadge tone={statusTone(po.status)}>
                          {translateDomainLabel(po.status, isAr)}
                        </StatusBadge>
                      </td>
                      <td className="num">
                        {formatMoney(po.total_amount, locale)} {po.currency_code}
                      </td>
                      <td className="num">{po.ordered_qty}</td>
                      <td className="num">{po.received_qty}</td>
                      <td className="num">{remaining}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </ContentContainer>
  );
}
