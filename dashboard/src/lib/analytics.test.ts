import assert from "node:assert/strict";
import test from "node:test";
import {
  buildCsv,
  filterProjects,
  filterPurchaseOrders,
  getAvailableCompanies,
  getCompanyAnalytics,
  resolveDefaultCompanyCode,
  sumAmountsByCurrency,
} from "./analytics.ts";
import type { GoldSnapshot } from "../types/gold.ts";

const makeSnapshot = (): GoldSnapshot => ({
  generated_at: "2026-12-31T16:00:00Z",
  default_company_code: "CO-A",
  refresh_mode: "periodic_snapshot",
  pipeline_meta: {
    run_id: "run-1",
    status: "success",
    dq_passed: true,
    total_checks: 54,
    passed_checks: 54,
    failed_checks: 0,
    reconciliation_ok: true,
    finished_at: "2026-12-31T16:00:00Z",
    refresh_mode: "periodic_snapshot",
  },
  company: { code: "CO-A", name_en: "Company A", name_ar: null },
  kpis: {
    total_projects: 2,
    active_projects: 1,
    total_contract_value: 1500,
    total_planned_budget: 2000,
    total_invoiced_revenue: 1000,
    total_actual_cost: 600,
    total_po_amount: 400,
    cancelled_po_amount: 100,
    po_count: 2,
    trial_balance_debit: 1000,
    trial_balance_credit: 1000,
    trial_balance_balanced: true,
    ledger_net_income: 400,
    total_assets: 1400,
    total_liabilities: 0,
    total_equity: 1000,
    balance_sheet_balanced: true,
  },
  projects: [
    {
      project_id: "p1", company_id: "c1", project_code: "P-1", project_name: "Tower A",
      activity: "contracting", status: "in_progress", currency_code: "EGP",
      contract_value: 1500, planned_budget: 1500, invoiced_revenue: 1000,
      billed_costs: 400, direct_expenses: 100, material_consumed_cost: 100,
      actual_cost: 600, budget_variance: 900, gross_profit: 400, progress_percent: 50,
    },
    {
      project_id: "p2", company_id: "c1", project_code: "P-2", project_name: "Gardens",
      activity: "development", status: "completed", currency_code: "EGP",
      contract_value: 0, planned_budget: 500, invoiced_revenue: 0,
      billed_costs: 0, direct_expenses: 0, material_consumed_cost: 0,
      actual_cost: 0, budget_variance: 500, gross_profit: 0, progress_percent: 100,
    },
  ],
  purchase_orders: [
    {
      po_id: "po1", company_id: "c1", po_number: "PO-1", supplier_id: "s1",
      supplier_name: "Steel Co", project_id: "p1", project_code: "P-1",
      order_date: "2026-12-05", currency_code: "EGP", status: "approved",
      total_amount: 400, ordered_qty: 10, received_qty: 4, fulfillment_pct: 40,
    },
    {
      po_id: "po2", company_id: "c1", po_number: "PO-2", supplier_id: "s2",
      supplier_name: "Paint Co", project_id: "p1", project_code: "P-1",
      order_date: "2026-12-20", currency_code: "USD", status: "cancelled",
      total_amount: 100, ordered_qty: 5, received_qty: 0, fulfillment_pct: 0,
    },
  ],
  inventory_by_movement_type: [],
  trial_balance: [],
  companies: {
    "CO-A": undefined as never,
    "CO-EMPTY": {
      company: { code: "CO-EMPTY", name_en: "Empty Co", name_ar: null },
      kpis: {
        total_projects: 0, active_projects: 0, total_contract_value: 0,
        total_planned_budget: 0, total_invoiced_revenue: 0, total_actual_cost: 0,
        total_po_amount: 0, cancelled_po_amount: 0, po_count: 0,
        trial_balance_debit: 0, trial_balance_credit: 0, trial_balance_balanced: true,
        ledger_net_income: 0, total_assets: 0, total_liabilities: 0,
        total_equity: 0, balance_sheet_balanced: true,
      },
      projects: [], purchase_orders: [], inventory_by_movement_type: [], trial_balance: [],
    },
  },
});

function hydrated(): GoldSnapshot {
  const s = makeSnapshot();
  s.companies!["CO-A"] = {
    company: s.company,
    kpis: s.kpis,
    projects: s.projects,
    purchase_orders: s.purchase_orders,
    inventory_by_movement_type: s.inventory_by_movement_type,
    trial_balance: s.trial_balance,
  };
  return s;
}

test("company isolation and empty company handling", () => {
  const snap = hydrated();
  assert.equal(resolveDefaultCompanyCode(snap), "CO-A");
  assert.equal(getAvailableCompanies(snap).length, 2);
  assert.equal(getCompanyAnalytics(snap, "CO-A")?.projects.length, 2);
  assert.equal(getCompanyAnalytics(snap, "CO-EMPTY")?.projects.length, 0);
  assert.equal(getCompanyAnalytics(snap, "UNKNOWN"), null);
});

test("project and PO filtering", () => {
  const snap = hydrated();
  assert.equal(filterProjects(snap.projects, { activity: "contracting" }).length, 1);
  assert.equal(filterProjects(snap.projects, { status: "completed" }).length, 1);
  assert.equal(filterProjects(snap.projects, { search: "tower" }).length, 1);
  assert.equal(
    filterPurchaseOrders(snap.purchase_orders, { fromDate: "2026-12-10" }).length,
    1
  );
  assert.equal(
    filterPurchaseOrders(snap.purchase_orders, { status: "approved" }).length,
    1
  );
});

test("currency totals never mix currencies", () => {
  const totals = sumAmountsByCurrency([
    { currency_code: "EGP", amount: 100 },
    { currency_code: "USD", amount: 50 },
    { currency_code: "egp", amount: 25.5 },
  ]);
  assert.deepEqual(totals, { EGP: 125.5, USD: 50 });
});

test("CSV export escapes commas and quotes", () => {
  const csv = buildCsv(
    ["Code", "Name"],
    [["P-1", 'Tower "A", North']]
  );
  assert.equal(csv, 'Code,Name\nP-1,"Tower ""A"", North"');
});
