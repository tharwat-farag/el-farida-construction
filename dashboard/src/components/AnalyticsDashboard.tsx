"use client";

import { useMemo, useState } from "react";
import type { GoldSnapshot } from "@/types/gold";

type TabId = "overview" | "projects" | "budget" | "procurement" | "finance";
type ActivityFilter = "all" | "contracting" | "development";

function formatEgp(value: number): string {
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

export default function AnalyticsDashboard({ data }: { data: GoldSnapshot }) {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [activityFilter, setActivityFilter] = useState<ActivityFilter>("all");

  const filteredProjects = useMemo(() => {
    if (activityFilter === "all") return data.projects;
    return data.projects.filter((p) => p.activity === activityFilter);
  }, [data.projects, activityFilter]);

  const totalDebit = useMemo(
    () => data.trial_balance.reduce((sum, r) => sum + r.total_debit, 0),
    [data.trial_balance]
  );
  const totalCredit = useMemo(
    () => data.trial_balance.reduce((sum, r) => sum + r.total_credit, 0),
    [data.trial_balance]
  );

  const rhsEquityCheck =
    data.kpis.total_liabilities + data.kpis.total_equity + data.kpis.ledger_net_income;

  const tabs: { id: TabId; label: string }[] = [
    { id: "overview", label: "Executive Overview" },
    { id: "projects", label: "Project Performance" },
    { id: "budget", label: "Budget vs Actual" },
    { id: "procurement", label: "Procurement & Materials" },
    { id: "finance", label: "Finance Summary" },
  ];

  const show = (id: TabId) => activeTab === "overview" || activeTab === id;

  return (
    <div className="shell">
      <header className="header">
        <div className="brand">
          <div className="brand-mark">SL</div>
          <div>
            <h1>SiteLedger Analytics</h1>
            <p>
              {data.company.name_en} ({data.company.code}) — Read-Only Gold Layer
            </p>
          </div>
        </div>
        <div className="meta-badges">
          <span className="badge badge-info">Source: Gold Star Schema</span>
          <span
            className={
              data.kpis.trial_balance_balanced ? "badge badge-ok" : "badge badge-danger"
            }
          >
            {data.kpis.trial_balance_balanced ? "Trial Balance Balanced" : "Unbalanced"}
          </span>
          <span
            className={
              data.kpis.balance_sheet_balanced ? "badge badge-ok" : "badge badge-danger"
            }
          >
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
            <div className="kpi-label">Active & Total Projects</div>
            <div className="kpi-value">{data.kpis.total_projects}</div>
            <div className="kpi-sub">Contracting &amp; Real Estate Development</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Total Planned Budget</div>
            <div className="kpi-value">{formatCompact(data.kpis.total_planned_budget)} EGP</div>
            <div className="kpi-sub">{formatEgp(data.kpis.total_planned_budget)} EGP</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Invoiced Revenue</div>
            <div className="kpi-value positive">
              {formatCompact(data.kpis.total_invoiced_revenue)} EGP
            </div>
            <div className="kpi-sub">{formatEgp(data.kpis.total_invoiced_revenue)} EGP</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Actual Project Cost</div>
            <div className="kpi-value">{formatCompact(data.kpis.total_actual_cost)} EGP</div>
            <div className="kpi-sub">Bills + Direct Expenses + Material Issues</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">PO Commitments</div>
            <div className="kpi-value">{formatCompact(data.kpis.total_po_amount)} EGP</div>
            <div className="kpi-sub">{data.kpis.po_count} Purchase Orders</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Ledger Net Income</div>
            <div
              className={`kpi-value ${
                data.kpis.ledger_net_income >= 0 ? "positive" : "negative"
              }`}
            >
              {formatEgp(data.kpis.ledger_net_income)} EGP
            </div>
            <div className="kpi-sub">From posted &amp; reversed journal entries</div>
          </div>
        </section>
      )}

      {show("projects") && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Project Performance</h2>
              <p className="card-subtitle">
                Operational summary from <code>dim_project</code> &amp;{" "}
                <code>fact_project_finance</code>
              </p>
            </div>
            <div className="filter-group" role="group" aria-label="Filter projects by activity">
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
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Project</th>
                  <th>Activity</th>
                  <th>Status</th>
                  <th>Progress</th>
                  <th className="num">Planned Budget</th>
                  <th className="num">Invoiced</th>
                  <th className="num">Actual Cost</th>
                  <th className="num">Gross Profit</th>
                </tr>
              </thead>
              <tbody>
                {filteredProjects.map((p) => (
                  <tr key={p.project_id}>
                    <td>
                      <strong>{p.project_code}</strong>
                    </td>
                    <td>{p.project_name}</td>
                    <td>{humanize(p.activity)}</td>
                    <td>
                      <span className={statusBadgeClass(p.status)}>{humanize(p.status)}</span>
                    </td>
                    <td>
                      <span className="progress-track">
                        <span
                          className="progress-fill"
                          style={{ width: `${Math.min(100, Math.max(0, p.progress_percent))}%` }}
                        />
                      </span>
                      {p.progress_percent.toFixed(0)}%
                    </td>
                    <td className="num">{formatEgp(p.planned_budget)}</td>
                    <td className="num">{formatEgp(p.invoiced_revenue)}</td>
                    <td className="num">{formatEgp(p.actual_cost)}</td>
                    <td className={`num ${p.gross_profit >= 0 ? "positive" : "negative"}`}>
                      {formatEgp(p.gross_profit)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {show("budget") && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Budget vs Actual Spend</h2>
              <p className="card-subtitle">
                Cost utilization combining supplier bills, direct expenses, and consumed materials
              </p>
            </div>
          </div>
          {filteredProjects.map((p) => {
            const pct =
              p.planned_budget > 0
                ? Math.min(100, (p.actual_cost / p.planned_budget) * 100)
                : 0;
            return (
              <div className="bar-row" key={`bva-${p.project_id}`}>
                <div className="bar-meta">
                  <span>
                    <strong>{p.project_code}</strong> — {p.project_name}
                  </span>
                  <span>
                    {formatEgp(p.actual_cost)} / {formatEgp(p.planned_budget)} {p.currency_code} (
                    {pct.toFixed(2)}%)
                  </span>
                </div>
                <div className="bar-track">
                  <div className="bar-actual" style={{ width: `${Math.max(pct, p.actual_cost > 0 ? 1.5 : 0)}%` }} />
                </div>
                <div className="kpi-sub">
                  Billed: {formatEgp(p.billed_costs)} · Direct Exp: {formatEgp(p.direct_expenses)} ·
                  Materials: {formatEgp(p.material_consumed_cost)} · Remaining Variance:{" "}
                  {formatEgp(p.budget_variance)}
                </div>
              </div>
            );
          })}
        </section>
      )}

      {show("procurement") && (
        <>
          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Procurement &amp; Purchase Orders</h2>
                <p className="card-subtitle">
                  PO fulfillment tracking from <code>fact_procurement_po</code>
                </p>
              </div>
            </div>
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
                  {data.purchase_orders.map((po) => (
                    <tr key={po.po_id}>
                      <td>
                        <strong>{po.po_number}</strong>
                      </td>
                      <td>{po.supplier_name}</td>
                      <td>{po.project_code}</td>
                      <td>{po.order_date}</td>
                      <td>
                        <span className={statusBadgeClass(po.status)}>{humanize(po.status)}</span>
                      </td>
                      <td className="num">
                        {po.received_qty} / {po.ordered_qty}
                      </td>
                      <td>
                        <span className="progress-track">
                          <span
                            className="progress-fill"
                            style={{ width: `${Math.min(100, po.fulfillment_pct)}%` }}
                          />
                        </span>
                        {po.fulfillment_pct.toFixed(0)}%
                      </td>
                      <td className="num">
                        {formatEgp(po.total_amount)} {po.currency_code}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Inventory Movements Summary</h2>
                <p className="card-subtitle">
                  Aggregated from <code>fact_inventory_movements</code>
                </p>
              </div>
            </div>
            <div className="movement-grid">
              {data.inventory_by_movement_type.map((m) => (
                <div className="movement-tile" key={m.movement_type}>
                  <div className="kpi-label">{humanize(m.movement_type)}</div>
                  <div className="kpi-value" style={{ fontSize: 19 }}>
                    {formatEgp(m.total_cost)}
                  </div>
                  <div className="kpi-sub">{m.count} movement(s)</div>
                </div>
              ))}
            </div>
          </section>
        </>
      )}

      {show("finance") && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Finance Summary &amp; Trial Balance</h2>
              <p className="card-subtitle">
                General ledger snapshot from <code>fact_journal_lines</code> (posted &amp; reversed
                entries net accurately)
              </p>
            </div>
          </div>

          <div className="equation-box">
            <div className="eq-card">
              <div className="kpi-label">Total Assets</div>
              <div className="kpi-value" style={{ fontSize: 20 }}>
                {formatEgp(data.kpis.total_assets)} EGP
              </div>
            </div>
            <div className="eq-card">
              <div className="kpi-label">Total Liabilities</div>
              <div className="kpi-value" style={{ fontSize: 20 }}>
                {formatEgp(data.kpis.total_liabilities)} EGP
              </div>
            </div>
            <div className="eq-card">
              <div className="kpi-label">Total Equity</div>
              <div className="kpi-value" style={{ fontSize: 20 }}>
                {formatEgp(data.kpis.total_equity)} EGP
              </div>
            </div>
            <div className="eq-card">
              <div className="kpi-label">L + E + Net Income</div>
              <div className="kpi-value positive" style={{ fontSize: 20 }}>
                {formatEgp(rhsEquityCheck)} EGP
              </div>
              <div className="kpi-sub">
                Net Income: {formatEgp(data.kpis.ledger_net_income)} EGP
              </div>
            </div>
          </div>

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
                    <td>
                      <strong>{row.account_code}</strong>
                    </td>
                    <td>{row.account_name_en}</td>
                    <td dir="rtl" style={{ textAlign: "right" }}>
                      {row.account_name_ar}
                    </td>
                    <td>
                      <span className="badge">{humanize(row.account_category)}</span>
                    </td>
                    <td className="num">{formatEgp(row.total_debit)}</td>
                    <td className="num">{formatEgp(row.total_credit)}</td>
                    <td className="num">{formatEgp(row.balance)}</td>
                  </tr>
                ))}
                <tr style={{ fontWeight: 700, background: "rgba(25, 181, 165, 0.08)" }}>
                  <td colSpan={4}>Totals</td>
                  <td className="num">{formatEgp(totalDebit)}</td>
                  <td className="num">{formatEgp(totalCredit)}</td>
                  <td className="num positive">
                    {Math.abs(totalDebit - totalCredit) < 0.01 ? "BALANCED" : "DIFF"}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      )}

      <footer className="footer">
        <span>EL FARIDA CONSTRUCTION / SiteLedger — Isolated Read-Only Analytics Dashboard</span>
        <span>Snapshot generated: {new Date(data.generated_at).toLocaleString("en-GB")}</span>
      </footer>
    </div>
  );
}
