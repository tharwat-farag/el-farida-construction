"use client";

import { useMemo, useState } from "react";
import {
  buildCsv,
  filterProjects,
  filterPurchaseOrders,
  getAvailableCompanies,
  getCompanyAnalytics,
  resolveDefaultCompanyCode,
} from "@/lib/analytics";
import type { GoldSnapshot } from "@/types/gold";

type TabId = "overview" | "projects" | "budget" | "procurement" | "finance";
type ActivityFilter = "all" | "contracting" | "development";

function formatMoney(value: number): string {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

function formatCompact(value: number): string {
  return new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumFractionDigits: 2,
  }).format(value);
}

function statusBadgeClass(status: string): string {
  const s = status.toLowerCase();
  if (s === "completed" || s === "received" || s === "posted") return "badge badge-ok";
  if (s === "in_progress" || s === "approved" || s === "partially_received") return "badge badge-info";
  if (s === "on_hold" || s === "draft" || s === "planned") return "badge badge-warn";
  if (s === "cancelled" || s === "rejected") return "badge badge-danger";
  return "badge";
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

export default function AnalyticsDashboard({ snapshot }: { snapshot: GoldSnapshot }) {
  const companyOptions = useMemo(() => getAvailableCompanies(snapshot), [snapshot]);
  const [selectedCompany, setSelectedCompany] = useState<string>(() =>
    resolveDefaultCompanyCode(snapshot)
  );
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [activityFilter, setActivityFilter] = useState<ActivityFilter>("all");
  const [projectStatus, setProjectStatus] = useState<string>("all");
  const [projectSearch, setProjectSearch] = useState<string>("");
  const [poStatus, setPoStatus] = useState<string>("all");
  const [poSearch, setPoSearch] = useState<string>("");

  const data = useMemo(
    () => getCompanyAnalytics(snapshot, selectedCompany),
    [snapshot, selectedCompany]
  );

  const filteredProjects = useMemo(
    () =>
      data
        ? filterProjects(data.projects, {
            activity: activityFilter,
            status: projectStatus,
            search: projectSearch,
          })
        : [],
    [data, activityFilter, projectStatus, projectSearch]
  );

  const filteredPos = useMemo(
    () =>
      data
        ? filterPurchaseOrders(data.purchase_orders, {
            status: poStatus,
            search: poSearch,
          })
        : [],
    [data, poStatus, poSearch]
  );

  if (!data) {
    return (
      <div className="shell">
        <div className="card">
          <h2 className="card-title">Company dataset unavailable</h2>
          <p className="card-subtitle">No Gold analytics found for {selectedCompany}.</p>
        </div>
      </div>
    );
  }

  const totalDebit = data.trial_balance.reduce((sum, r) => sum + r.total_debit, 0);
  const totalCredit = data.trial_balance.reduce((sum, r) => sum + r.total_credit, 0);
  const rhsEquityCheck =
    data.kpis.total_liabilities + data.kpis.total_equity + data.kpis.ledger_net_income;
  const pm = snapshot.pipeline_meta;

  const tabs: { id: TabId; label: string }[] = [
    { id: "overview", label: "Executive Overview" },
    { id: "projects", label: "Project Performance" },
    { id: "budget", label: "Budget vs Actual" },
    { id: "procurement", label: "Procurement & Materials" },
    { id: "finance", label: "Finance Summary" },
  ];

  const show = (id: TabId) => activeTab === "overview" || activeTab === id;

  const exportProjectsCsv = () => {
    const csv = buildCsv(
      ["Code", "Project", "Activity", "Status", "Currency", "Contract Value", "Planned Budget", "Invoiced", "Actual Cost", "Variance", "Gross Profit", "Physical Progress %"],
      filteredProjects.map((p) => [
        p.project_code, p.project_name, p.activity, p.status, p.currency_code,
        p.contract_value, p.planned_budget, p.invoiced_revenue, p.actual_cost,
        p.budget_variance, p.gross_profit, p.progress_percent,
      ])
    );
    downloadCsv(`projects-${data.company.code}.csv`, csv);
  };

  const exportPosCsv = () => {
    const csv = buildCsv(
      ["PO Number", "Supplier", "Project", "Order Date", "Status", "Currency", "Total Amount", "Ordered Qty", "Received Qty", "Fulfillment %"],
      filteredPos.map((po) => [
        po.po_number, po.supplier_name, po.project_code, po.order_date, po.status,
        po.currency_code, po.total_amount, po.ordered_qty, po.received_qty, po.fulfillment_pct,
      ])
    );
    downloadCsv(`purchase-orders-${data.company.code}.csv`, csv);
  };

  return (
    <div className="shell">
      <header className="header">
        <div className="brand">
          <div className="brand-mark">SL</div>
          <div>
            <h1>SiteLedger Analytics</h1>
            <p>
              {data.company.name_en} ({data.company.code}) — Read-Only Gold Layer (Periodic Snapshot)
            </p>
          </div>
        </div>
        <div className="meta-badges">
          <select
            aria-label="Select company"
            value={selectedCompany}
            onChange={(e) => setSelectedCompany(e.target.value)}
            style={{
              background: "#10203a",
              color: "#f1f5f9",
              border: "1px solid #1e3354",
              borderRadius: 8,
              padding: "6px 10px",
              fontSize: 12,
              fontWeight: 600,
            }}
          >
            {companyOptions.map((c) => (
              <option key={c.code} value={c.code}>
                {c.code} — {c.name_en} ({c.project_count} proj.)
              </option>
            ))}
          </select>
          {pm ? (
            <span className={pm.dq_passed ? "badge badge-ok" : "badge badge-danger"}>
              DQ: {pm.passed_checks}/{pm.total_checks} {pm.dq_passed ? "PASS" : "FAIL"}
            </span>
          ) : null}
          <span className={data.kpis.trial_balance_balanced ? "badge badge-ok" : "badge badge-danger"}>
            {data.kpis.trial_balance_balanced ? "Trial Balance Balanced" : "TB Unbalanced"}
          </span>
          <span className={data.kpis.balance_sheet_balanced ? "badge badge-ok" : "badge badge-danger"}>
            {data.kpis.balance_sheet_balanced ? "Balance Sheet Valid" : "BS Mismatch"}
          </span>
        </div>
      </header>

      <nav className="nav-tabs" aria-label="Dashboard sections">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={activeTab === tab.id ? "tab-btn active" : "tab-btn"}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {activeTab === "overview" && (
        <section className="kpi-grid" aria-label="Key Performance Indicators">
          <div className="kpi-card">
            <div className="kpi-label">Total Contract Value</div>
            <div className="kpi-value positive">{formatCompact(data.kpis.total_contract_value)} EGP</div>
            <div className="kpi-sub">{formatMoney(data.kpis.total_contract_value)} EGP (committed contracts)</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Projects (Active / Total)</div>
            <div className="kpi-value">
              {data.kpis.active_projects ?? 0} / {data.kpis.total_projects}
            </div>
            <div className="kpi-sub">Contracting &amp; Real Estate Development</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Total Planned Budget</div>
            <div className="kpi-value">{formatCompact(data.kpis.total_planned_budget)} EGP</div>
            <div className="kpi-sub">{formatMoney(data.kpis.total_planned_budget)} EGP</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Invoiced Revenue</div>
            <div className="kpi-value positive">{formatCompact(data.kpis.total_invoiced_revenue)} EGP</div>
            <div className="kpi-sub">{formatMoney(data.kpis.total_invoiced_revenue)} EGP</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Actual Project Cost</div>
            <div className="kpi-value">{formatCompact(data.kpis.total_actual_cost)} EGP</div>
            <div className="kpi-sub">Bills + Direct Expenses + Material Issues</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Active PO Commitments</div>
            <div className="kpi-value">{formatCompact(data.kpis.total_po_amount)} EGP</div>
            <div className="kpi-sub">
              {data.kpis.po_count} PO(s) · Cancelled: {formatMoney(data.kpis.cancelled_po_amount ?? 0)}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Ledger Net Income</div>
            <div className={`kpi-value ${data.kpis.ledger_net_income >= 0 ? "positive" : "negative"}`}>
              {formatMoney(data.kpis.ledger_net_income)} EGP
            </div>
            <div className="kpi-sub">Posted &amp; reversed journal entries</div>
          </div>
        </section>
      )}

      {show("projects") && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Project Performance</h2>
              <p className="card-subtitle">
                From <code>dim_project</code> &amp; <code>fact_project_finance</code> (progress column reflects physical completion %)
              </p>
            </div>
            <div className="filter-group" style={{ flexWrap: "wrap" }}>
              <input
                type="search"
                value={projectSearch}
                onChange={(e) => setProjectSearch(e.target.value)}
                placeholder="Search project..."
                style={{
                  background: "#10203a",
                  color: "#f1f5f9",
                  border: "1px solid #1e3354",
                  borderRadius: 8,
                  padding: "5px 10px",
                  fontSize: 12,
                }}
              />
              <select
                aria-label="Filter project status"
                value={projectStatus}
                onChange={(e) => setProjectStatus(e.target.value)}
                style={{
                  background: "#10203a",
                  color: "#f1f5f9",
                  border: "1px solid #1e3354",
                  borderRadius: 8,
                  padding: "5px 8px",
                  fontSize: 12,
                }}
              >
                <option value="all">All Statuses</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
                <option value="planned">Planned</option>
                <option value="on_hold">On Hold</option>
                <option value="cancelled">Cancelled</option>
              </select>
              {(["all", "contracting", "development"] as ActivityFilter[]).map((f) => (
                <button
                  key={f}
                  type="button"
                  className={activityFilter === f ? "pill-btn active" : "pill-btn"}
                  onClick={() => setActivityFilter(f)}
                >
                  {humanize(f)}
                </button>
              ))}
              <button type="button" className="pill-btn" onClick={exportProjectsCsv}>
                Export CSV
              </button>
            </div>
          </div>
          {filteredProjects.length === 0 ? (
            <p className="card-subtitle">No projects match this company/filter selection.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Project</th>
                    <th>Activity</th>
                    <th>Status</th>
                    <th>Physical %</th>
                    <th className="num">Contract Value</th>
                    <th className="num">Planned Budget</th>
                    <th className="num">Actual Cost</th>
                    <th className="num">Gross Profit</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredProjects.map((p) => (
                    <tr key={p.project_id}>
                      <td><strong>{p.project_code}</strong></td>
                      <td>{p.project_name}</td>
                      <td>{humanize(p.activity)}</td>
                      <td><span className={statusBadgeClass(p.status)}>{humanize(p.status)}</span></td>
                      <td>
                        <span className="progress-track">
                          <span className="progress-fill" style={{ width: `${Math.min(100, Math.max(0, p.progress_percent))}%` }} />
                        </span>
                        {p.progress_percent.toFixed(0)}%
                      </td>
                      <td className="num">{formatMoney(p.contract_value)}</td>
                      <td className="num">{formatMoney(p.planned_budget)}</td>
                      <td className="num">{formatMoney(p.actual_cost)}</td>
                      <td className={`num ${p.gross_profit >= 0 ? "positive" : "negative"}`}>
                        {formatMoney(p.gross_profit)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {show("budget") && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Budget vs Actual Spend</h2>
              <p className="card-subtitle">
                Combines supplier bills, direct expenses, and net consumed material issues
              </p>
            </div>
          </div>
          {filteredProjects.length === 0 ? (
            <p className="card-subtitle">No project budget data available for this company.</p>
          ) : (
            filteredProjects.map((p) => {
              const pct = p.planned_budget > 0 ? Math.min(100, (p.actual_cost / p.planned_budget) * 100) : 0;
              return (
                <div className="bar-row" key={`bva-${p.project_id}`}>
                  <div className="bar-meta">
                    <span><strong>{p.project_code}</strong> — {p.project_name}</span>
                    <span>{formatMoney(p.actual_cost)} / {formatMoney(p.planned_budget)} {p.currency_code} ({pct.toFixed(2)}%)</span>
                  </div>
                  <div className="bar-track">
                    <div className="bar-actual" style={{ width: `${Math.max(pct, p.actual_cost > 0 ? 1.5 : 0)}%` }} />
                  </div>
                  <div className="kpi-sub">
                    Billed: {formatMoney(p.billed_costs)} · Direct Exp: {formatMoney(p.direct_expenses)} · Materials: {formatMoney(p.material_consumed_cost)} · Remaining Variance: {formatMoney(p.budget_variance)}
                  </div>
                </div>
              );
            })
          )}
        </section>
      )}

      {show("procurement") && (
        <>
          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Procurement &amp; Purchase Orders</h2>
                <p className="card-subtitle">
                  Active vs cancelled PO fulfillment from <code>fact_procurement_po</code>
                </p>
              </div>
              <div className="filter-group" style={{ flexWrap: "wrap" }}>
                <input
                  type="search"
                  value={poSearch}
                  onChange={(e) => setPoSearch(e.target.value)}
                  placeholder="Search PO / supplier..."
                  style={{
                    background: "#10203a",
                    color: "#f1f5f9",
                    border: "1px solid #1e3354",
                    borderRadius: 8,
                    padding: "5px 10px",
                    fontSize: 12,
                  }}
                />
                <select
                  aria-label="Filter PO status"
                  value={poStatus}
                  onChange={(e) => setPoStatus(e.target.value)}
                  style={{
                    background: "#10203a",
                    color: "#f1f5f9",
                    border: "1px solid #1e3354",
                    borderRadius: 8,
                    padding: "5px 8px",
                    fontSize: 12,
                  }}
                >
                  <option value="all">All Statuses</option>
                  <option value="draft">Draft</option>
                  <option value="approved">Approved</option>
                  <option value="partially_received">Partially Received</option>
                  <option value="received">Received</option>
                  <option value="cancelled">Cancelled</option>
                </select>
                <button type="button" className="pill-btn" onClick={exportPosCsv}>
                  Export CSV
                </button>
              </div>
            </div>
            {filteredPos.length === 0 ? (
              <p className="card-subtitle">No purchase orders match this company/filter selection.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>PO Number</th>
                      <th>Supplier</th>
                      <th>Project</th>
                      <th>Date</th>
                      <th>Status</th>
                      <th className="num">Ordered / Received</th>
                      <th>Fulfillment</th>
                      <th className="num">Total Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredPos.map((po) => (
                      <tr key={po.po_id}>
                        <td><strong>{po.po_number}</strong></td>
                        <td>{po.supplier_name}</td>
                        <td>{po.project_code}</td>
                        <td>{po.order_date}</td>
                        <td><span className={statusBadgeClass(po.status)}>{humanize(po.status)}</span></td>
                        <td className="num">{po.received_qty} / {po.ordered_qty}</td>
                        <td>
                          <span className="progress-track">
                            <span className="progress-fill" style={{ width: `${Math.min(100, po.fulfillment_pct)}%` }} />
                          </span>
                          {po.fulfillment_pct.toFixed(0)}%
                        </td>
                        <td className="num">{formatMoney(po.total_amount)} {po.currency_code}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {data.suppliers && data.suppliers.length > 0 && (
            <section className="card">
              <div className="card-head">
                <div>
                  <h2 className="card-title">Supplier Breakdown</h2>
                  <p className="card-subtitle">Grouped by supplier and currency</p>
                </div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Supplier</th>
                      <th>Currency</th>
                      <th className="num">PO Count</th>
                      <th className="num">Active Value</th>
                      <th className="num">Cancelled Value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.suppliers.map((s) => (
                      <tr key={`${s.supplier_name}-${s.currency_code}`}>
                        <td>{s.supplier_name}</td>
                        <td>{s.currency_code}</td>
                        <td className="num">{s.po_count}</td>
                        <td className="num">{formatMoney(s.active_amount)}</td>
                        <td className="num">{formatMoney(s.cancelled_amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Inventory Movement Totals</h2>
                <p className="card-subtitle">
                  Cumulative movement activity from <code>fact_inventory_movements</code> (not current on-hand stock balance)
                </p>
              </div>
            </div>
            {data.inventory_by_movement_type.length === 0 ? (
              <p className="card-subtitle">No inventory movements recorded for this company.</p>
            ) : (
              <div className="movement-grid">
                {data.inventory_by_movement_type.map((m) => (
                  <div className="movement-tile" key={m.movement_type}>
                    <div className="kpi-label">{humanize(m.movement_type)}</div>
                    <div className="kpi-value" style={{ fontSize: 19 }}>{formatMoney(m.total_cost)}</div>
                    <div className="kpi-sub">{m.count} movement(s)</div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {show("finance") && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Finance Summary &amp; Trial Balance</h2>
              <p className="card-subtitle">
                General ledger snapshot from <code>fact_journal_lines</code> (posted &amp; reversed entries net accurately)
              </p>
            </div>
          </div>

          <div className="equation-box">
            <div className="eq-card">
              <div className="kpi-label">Total Assets</div>
              <div className="kpi-value" style={{ fontSize: 20 }}>{formatMoney(data.kpis.total_assets)} EGP</div>
            </div>
            <div className="eq-card">
              <div className="kpi-label">Total Liabilities</div>
              <div className="kpi-value" style={{ fontSize: 20 }}>{formatMoney(data.kpis.total_liabilities)} EGP</div>
            </div>
            <div className="eq-card">
              <div className="kpi-label">Total Equity</div>
              <div className="kpi-value" style={{ fontSize: 20 }}>{formatMoney(data.kpis.total_equity)} EGP</div>
            </div>
            <div className="eq-card">
              <div className="kpi-label">L + E + Net Income</div>
              <div className="kpi-value positive" style={{ fontSize: 20 }}>{formatMoney(rhsEquityCheck)} EGP</div>
              <div className="kpi-sub">Net Income: {formatMoney(data.kpis.ledger_net_income)} EGP</div>
            </div>
          </div>

          {data.trial_balance.length === 0 ? (
            <p className="card-subtitle">No posted journal lines recorded for this company.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Account (EN)</th>
                    <th>Account (AR)</th>
                    <th>Category</th>
                    <th className="num">Debit</th>
                    <th className="num">Credit</th>
                    <th className="num">Net Balance</th>
                  </tr>
                </thead>
                <tbody>
                  {data.trial_balance.map((row) => (
                    <tr key={row.account_code}>
                      <td><strong>{row.account_code}</strong></td>
                      <td>{row.account_name_en}</td>
                      <td dir="rtl" style={{ textAlign: "right" }}>{row.account_name_ar}</td>
                      <td><span className="badge">{humanize(row.account_category)}</span></td>
                      <td className="num">{formatMoney(row.total_debit)}</td>
                      <td className="num">{formatMoney(row.total_credit)}</td>
                      <td className="num">{formatMoney(row.balance)}</td>
                    </tr>
                  ))}
                  <tr style={{ fontWeight: 700, background: "rgba(25, 181, 165, 0.08)" }}>
                    <td colSpan={4}>Totals</td>
                    <td className="num">{formatMoney(totalDebit)}</td>
                    <td className="num">{formatMoney(totalCredit)}</td>
                    <td className="num positive">
                      {Math.abs(totalDebit - totalCredit) < 0.01 ? "BALANCED" : "DIFF"}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      <footer className="footer">
        <span>
          EL FARIDA CONSTRUCTION / SiteLedger — Read-Only Gold Snapshot (Real Estate unit/sales Gold models deferred)
        </span>
        <span>
          Refresh: Periodic Snapshot · Generated: {new Date(snapshot.generated_at).toLocaleString("en-GB")}
          {pm ? ` · Run: ${pm.status.toUpperCase()} (${pm.passed_checks}/${pm.total_checks} DQ)` : ""}
        </span>
      </footer>
    </div>
  );
}
