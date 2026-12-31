export interface ObservabilityRun {
  run_id: string;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  mode: string;
  company_filter: string | null;
  status: string;
  dq_passed: boolean | null;
  bronze_dataset_count: number;
  silver_table_count: number;
  gold_table_count: number;
  rejected_count: number;
  error_message: string | null;
  has_dq_summary: boolean;
}

export interface ReconProcurementRow {
  company_id: string;
  currency_code: string;
  bronze_total: string;
  gold_total: string;
  diff: string;
  ok: boolean;
}

export interface ReconInventoryRow {
  company_id: string;
  currency_code: string;
  bronze_cost: string;
  gold_cost: string;
  cost_diff: string;
  bronze_qty: string;
  gold_qty: string;
  qty_diff: string;
  ok: boolean;
}

export interface ReconFinanceRow {
  company_id: string;
  bronze_debit: string;
  gold_debit: string;
  debit_diff: string;
  bronze_credit: string;
  gold_credit: string;
  credit_diff: string;
  balance_diff: string;
  ok: boolean;
}

export interface ObservabilityDqSummary {
  run_id: string;
  ok: boolean;
  total_checks: number;
  passed_checks: number;
  failed_checks: number;
  errors: string[];
  reconciliation: {
    ok: boolean;
    tolerance: string;
    procurement: ReconProcurementRow[];
    inventory: ReconInventoryRow[];
    finance: ReconFinanceRow[];
    mismatches: unknown[];
  };
  freshness: {
    ok: boolean;
    max_age_hours: number | null;
    latest_successful_run_at: string | null;
    latest_run_age_hours: number | null;
    oldest_bronze_age_hours: number | null;
    missing_bronze_files: string[];
  };
}

export interface ObservabilityCategory {
  key: string;
  label_en: string;
  label_ar: string;
  expected_count: number;
}

export interface ObservabilitySnapshot {
  exported_at: string;
  refresh_mode: string;
  source: string;
  individual_checks_persisted: boolean;
  summary: {
    total_runs: number;
    successful_runs: number;
    failed_runs: number;
    latest_run: ObservabilityRun | null;
    last_successful_run: ObservabilityRun | null;
  };
  medallion: {
    bronze: {
      source_run_id: string | null;
      dataset_count: number;
      total_rows: number;
      datasets: Record<string, number>;
    };
    silver: {
      table_count: number;
      total_rows: number;
      rejected_count: number;
      tables: Record<string, number>;
    };
    gold: {
      dimension_count: number;
      fact_count: number;
      table_count: number;
      total_rows: number;
      tables: Record<string, number>;
    };
  };
  dq_categories: ObservabilityCategory[];
  latest_dq: ObservabilityDqSummary | null;
  execution_config: {
    execution_mode: string;
    incremental_supported: boolean;
    cdc_supported: boolean;
    ci_mode: string;
    default_timeout_seconds: number;
    default_max_retries: number;
    stale_lock_seconds: number;
    automated_test_count: number;
  };
  runs: ObservabilityRun[];
}
