export interface GoldCompany {
  company_id?: string;
  code: string;
  name_en: string;
  name_ar: string | null;
}

export interface GoldKpis {
  total_projects: number;
  active_projects?: number;
  total_contract_value: number;
  total_planned_budget: number;
  total_invoiced_revenue: number;
  total_actual_cost: number;
  total_po_amount: number;
  cancelled_po_amount?: number;
  po_count: number;
  trial_balance_debit: number;
  trial_balance_credit: number;
  trial_balance_balanced: boolean;
  ledger_revenue?: number;
  ledger_expenses?: number;
  ledger_net_income: number;
  total_assets: number;
  total_liabilities: number;
  total_equity: number;
  balance_sheet_balanced: boolean;
}

export interface GoldProject {
  project_id: string;
  company_id: string;
  project_code: string;
  project_name: string;
  activity: string;
  status: string;
  currency_code: string;
  contract_value: number;
  planned_budget: number;
  invoiced_revenue: number;
  billed_costs: number;
  direct_expenses: number;
  material_consumed_cost: number;
  actual_cost: number;
  budget_variance: number;
  gross_profit: number;
  progress_percent: number;
}

export interface GoldPurchaseOrder {
  po_id: string;
  company_id: string;
  po_number: string;
  supplier_id: string;
  supplier_name: string;
  project_id: string;
  project_code: string;
  order_date: string;
  currency_code: string;
  status: string;
  total_amount: number;
  ordered_qty: number;
  received_qty: number;
  fulfillment_pct: number;
}

export interface GoldSupplierSummary {
  supplier_name: string;
  currency_code: string;
  po_count: number;
  active_amount: number;
  cancelled_amount: number;
}

export interface GoldInventoryMovement {
  movement_type: string;
  count: number;
  total_cost: number;
}

export interface GoldMaterialSummary {
  material_code: string;
  currency_code: string;
  movement_count: number;
  total_qty: number;
  total_cost: number;
}

export interface GoldTrialBalanceRow {
  account_code: string;
  account_name_en: string;
  account_name_ar: string;
  account_category: string;
  total_debit: number;
  total_credit: number;
  balance: number;
}

export interface GoldPipelineMeta {
  run_id: string;
  status: string;
  dq_passed: boolean;
  total_checks: number;
  passed_checks: number;
  failed_checks: number;
  reconciliation_ok: boolean;
  finished_at: string;
  refresh_mode: string;
}

export interface GoldCompanyDataset {
  company: GoldCompany;
  kpis: GoldKpis;
  projects: GoldProject[];
  purchase_orders: GoldPurchaseOrder[];
  suppliers?: GoldSupplierSummary[];
  inventory_by_movement_type: GoldInventoryMovement[];
  inventory_by_material?: GoldMaterialSummary[];
  trial_balance: GoldTrialBalanceRow[];
}

export interface GoldSnapshot extends GoldCompanyDataset {
  generated_at: string;
  default_company_code?: string;
  refresh_mode?: string;
  pipeline_meta?: GoldPipelineMeta;
  companies?: Record<string, GoldCompanyDataset>;
}
