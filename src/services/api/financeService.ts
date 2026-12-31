import { apiClient, ApiError } from './apiClient';
import { API_CONFIG } from './apiConfig';

export interface FinanceDashboardDto {
  base_currency_code: string;
  total_cash_position: string;
  total_bank_balance: string;
  total_receivables: string;
  total_payables: string;
  total_invoiced_revenue: string;
  total_expenses: string;
  net_profit: string;
  overdue_invoices_count: number;
  pending_journals_count: number;
  posted_journals_count: number;
}

export interface AccountDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
  parent_id: string | null;
  category: string;
  account_type: string;
  normal_balance: string;
  currency_code: string | null;
  is_active: boolean;
  is_system: boolean;
  allow_journal_entries: boolean;
}

export interface AccountingPeriodDto {
  id: string;
  fiscal_year_id: string;
  period_number: number;
  name: string;
  start_date: string;
  end_date: string;
  status: string;
  closed_at: string | null;
  reopened_at: string | null;
  reopen_reason: string | null;
}

export interface FiscalYearDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
  start_date: string;
  end_date: string;
  status: string;
  periods: AccountingPeriodDto[];
}

export interface JournalLineDto {
  id: string;
  line_number: number;
  account_id: string;
  description: string | null;
  debit: string;
  credit: string;
  base_debit: string;
  base_credit: string;
}

export interface JournalEntryDto {
  id: string;
  journal_number: string;
  journal_date: string;
  description: string;
  currency_code: string;
  total_debit: string;
  total_credit: string;
  status: string;
  posted_at: string | null;
  lines: JournalLineDto[];
}

export interface CashAccountDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
  currency_code: string;
  opening_balance: string;
  current_balance: string;
  is_active: boolean;
}

export interface BankAccountDto {
  id: string;
  code: string;
  bank_name: string;
  account_name: string;
  account_number_masked: string | null;
  iban: string | null;
  currency_code: string;
  opening_balance: string;
  current_balance: string;
  is_active: boolean;
}

export interface BankTransactionDto {
  id: string;
  transaction_number: string;
  tx_type: string;
  tx_date: string;
  currency_code: string;
  amount: string;
  description: string;
  is_reconciled: boolean;
}

export interface CustomerInvoiceDto {
  id: string;
  invoice_number: string;
  customer_id: string;
  invoice_date: string;
  due_date: string;
  currency_code: string;
  subtotal: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  paid_amount: string;
  outstanding_amount: string;
  status: string;
}

export interface SupplierBillDto {
  id: string;
  bill_number: string;
  supplier_id: string;
  bill_date: string;
  due_date: string;
  currency_code: string;
  subtotal: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  paid_amount: string;
  outstanding_amount: string;
  status: string;
}

export interface PaymentDto {
  id: string;
  direction: string;
  currency_code: string;
  amount: string;
  payment_method: string;
  reference_number: string | null;
  paid_at: string;
  allocated_amount: string;
  unallocated_amount: string;
}

export interface ExpenseDto {
  id: string;
  currency_code: string;
  amount: string;
  base_amount: string;
  description: string;
  reference_number: string | null;
  occurred_at: string;
}

export interface BudgetDto {
  id: string;
  budget_number: string;
  name_en: string;
  name_ar: string | null;
  budget_type: string;
  currency_code: string;
  total_amount: string;
  status: string;
  version_number: number;
}

export interface TrialBalanceRowDto {
  account_id: string;
  account_code: string;
  account_name_en: string;
  account_name_ar: string | null;
  category: string;
  total_debit: string;
  total_credit: string;
  balance: string;
}

export interface TrialBalanceDto {
  base_currency_code: string;
  total_debit: string;
  total_credit: string;
  is_balanced: boolean;
  rows: TrialBalanceRowDto[];
}

export interface StatementSummaryDto {
  base_currency_code: string;
  total_revenue: string;
  total_expenses: string;
  net_income: string;
  total_assets: string;
  total_liabilities: string;
  total_equity: string;
  is_balance_sheet_balanced: boolean;
}

export interface AgingBucketDto {
  bucket_0_30: string;
  bucket_31_60: string;
  bucket_61_90: string;
  bucket_90_plus: string;
  total_outstanding: string;
}

export interface CostCenterDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
  cost_center_type: string;
  project_id: string | null;
  is_active: boolean;
}

export interface ExpenseCategoryDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
}

export interface TaxRateDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
  rate_percent: string;
  is_inclusive: boolean;
  is_active: boolean;
}

export interface GeneralLedgerLineDto {
  journal_id: string;
  journal_number: string;
  journal_date: string;
  description: string;
  debit: string;
  credit: string;
  running_balance: string;
}

export interface GeneralLedgerDto {
  account_id: string;
  account_code: string;
  account_name_en: string;
  account_name_ar: string | null;
  normal_balance: string;
  base_currency_code: string;
  opening_balance: string;
  total_debit: string;
  total_credit: string;
  closing_balance: string;
  lines: GeneralLedgerLineDto[];
}

export interface CashFlowStatementDto {
  base_currency_code: string;
  opening_cash_balance: string;
  cash_inflows: string;
  cash_outflows: string;
  net_cash_flow: string;
  closing_cash_balance: string;
  operating_inflows: string;
  operating_outflows: string;
  bank_charges_outflow: string;
}

export interface ProjectProfitabilityRowDto {
  project_id: string;
  project_code: string;
  project_name: string;
  activity: string;
  contract_value: string;
  approved_budget: string;
  invoiced_revenue: string;
  cash_collected: string;
  direct_expenses: string;
  supplier_billed_costs: string;
  actual_cost: string;
  gross_profit: string;
  cost_variance: string;
}

export interface ProjectProfitabilityDto {
  base_currency_code: string;
  projects: ProjectProfitabilityRowDto[];
}

export interface BudgetVsActualRowDto {
  budget_id: string;
  budget_number: string;
  name_en: string;
  name_ar: string | null;
  status: string;
  currency_code: string;
  planned_amount: string;
  actual_spent: string;
  remaining_budget: string;
  variance: string;
  utilization_percent: string;
}

export interface BudgetVsActualDto {
  base_currency_code: string;
  rows: BudgetVsActualRowDto[];
}

export interface TaxSummaryDto {
  base_currency_code: string;
  total_taxable_sales: string;
  total_output_tax: string;
  total_taxable_purchases: string;
  total_input_tax: string;
  net_tax_position: string;
}

export const financeService = {
  getDashboard(): Promise<FinanceDashboardDto> {
    return apiClient.get<FinanceDashboardDto>('/finance/dashboard');
  },
  listAccounts(category?: string): Promise<AccountDto[]> {
    const q = category ? `?category=${encodeURIComponent(category)}` : '';
    return apiClient.get<AccountDto[]>(`/finance/accounts${q}`);
  },
  seedAccounts(): Promise<AccountDto[]> {
    return apiClient.post<AccountDto[]>('/finance/accounts/seed', {});
  },
  listFiscalYears(): Promise<FiscalYearDto[]> {
    return apiClient.get<FiscalYearDto[]>('/finance/periods');
  },
  closePeriod(periodId: string): Promise<AccountingPeriodDto> {
    return apiClient.post<AccountingPeriodDto>(`/finance/periods/${periodId}/close`, {});
  },
  listJournals(status?: string): Promise<JournalEntryDto[]> {
    const q = status ? `?status=${encodeURIComponent(status)}` : '';
    return apiClient.get<JournalEntryDto[]>(`/finance/journals${q}`);
  },
  postJournal(journalId: string): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>(`/finance/journals/${journalId}/post`, {});
  },
  listCashAccounts(): Promise<CashAccountDto[]> {
    return apiClient.get<CashAccountDto[]>('/finance/cash-accounts');
  },
  listBankAccounts(): Promise<BankAccountDto[]> {
    return apiClient.get<BankAccountDto[]>('/finance/bank-accounts');
  },
  listBankTransactions(): Promise<BankTransactionDto[]> {
    return apiClient.get<BankTransactionDto[]>('/finance/bank-transactions');
  },
  reconcileBankTransaction(txId: string): Promise<BankTransactionDto> {
    return apiClient.post<BankTransactionDto>(`/finance/bank-transactions/${txId}/reconcile`, {});
  },
  listInvoices(status?: string): Promise<CustomerInvoiceDto[]> {
    const q = status ? `?status=${encodeURIComponent(status)}` : '';
    return apiClient.get<CustomerInvoiceDto[]>(`/finance/invoices${q}`);
  },
  approveInvoice(invoiceId: string): Promise<CustomerInvoiceDto> {
    return apiClient.post<CustomerInvoiceDto>(`/finance/invoices/${invoiceId}/approve`, {});
  },
  listSupplierBills(status?: string): Promise<SupplierBillDto[]> {
    const q = status ? `?status=${encodeURIComponent(status)}` : '';
    return apiClient.get<SupplierBillDto[]>(`/finance/supplier-bills${q}`);
  },
  approveSupplierBill(billId: string): Promise<SupplierBillDto> {
    return apiClient.post<SupplierBillDto>(`/finance/supplier-bills/${billId}/approve`, {});
  },
  listPayments(direction?: string): Promise<PaymentDto[]> {
    const q = direction ? `?direction=${encodeURIComponent(direction)}` : '';
    return apiClient.get<PaymentDto[]>(`/finance/payments${q}`);
  },
  listExpenses(): Promise<ExpenseDto[]> {
    return apiClient.get<ExpenseDto[]>('/finance/expenses');
  },
  listBudgets(): Promise<BudgetDto[]> {
    return apiClient.get<BudgetDto[]>('/finance/budgets');
  },
  approveBudget(budgetId: string): Promise<BudgetDto> {
    return apiClient.post<BudgetDto>(`/finance/budgets/${budgetId}/approve`, {});
  },
  getTrialBalance(): Promise<TrialBalanceDto> {
    return apiClient.get<TrialBalanceDto>('/finance/reports/trial-balance');
  },
  getStatementsSummary(): Promise<StatementSummaryDto> {
    return apiClient.get<StatementSummaryDto>('/finance/reports/statements');
  },
  getReceivablesAging(): Promise<AgingBucketDto> {
    return apiClient.get<AgingBucketDto>('/finance/reports/receivables-aging');
  },
  getPayablesAging(): Promise<AgingBucketDto> {
    return apiClient.get<AgingBucketDto>('/finance/reports/payables-aging');
  },
  listCostCenters(): Promise<CostCenterDto[]> {
    return apiClient.get<CostCenterDto[]>('/finance/cost-centers');
  },
  createCostCenter(payload: {
    code: string;
    name_en: string;
    name_ar?: string;
    cost_center_type: 'company' | 'project' | 'department';
    project_id?: string;
  }): Promise<CostCenterDto> {
    return apiClient.post<CostCenterDto>('/finance/cost-centers', payload);
  },
  listExpenseCategories(): Promise<ExpenseCategoryDto[]> {
    return apiClient.get<ExpenseCategoryDto[]>('/finance/expense-categories');
  },
  listTaxRates(): Promise<TaxRateDto[]> {
    return apiClient.get<TaxRateDto[]>('/finance/tax-rates');
  },
  createJournal(payload: {
    journal_date: string;
    description: string;
    currency_code: string;
    lines: { account_id: string; description?: string; debit: string; credit: string; project_id?: string; cost_center_id?: string }[];
  }): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>('/finance/journals', payload);
  },
  createInvoice(payload: {
    customer_id: string;
    project_id?: string;
    invoice_date: string;
    due_date: string;
    currency_code: string;
    notes?: string;
    lines: { description: string; quantity: string; unit_price: string; discount_amount?: string; tax_rate_id?: string }[];
  }): Promise<CustomerInvoiceDto> {
    return apiClient.post<CustomerInvoiceDto>('/finance/invoices', payload);
  },
  postInvoiceJournal(invoiceId: string): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>(`/finance/invoices/${invoiceId}/post`, {});
  },
  createSupplierBill(payload: {
    supplier_id: string;
    supplier_invoice_ref?: string;
    project_id?: string;
    bill_date: string;
    due_date: string;
    currency_code: string;
    notes?: string;
    lines: { description: string; quantity: string; unit_price: string; discount_amount?: string; tax_rate_id?: string }[];
  }): Promise<SupplierBillDto> {
    return apiClient.post<SupplierBillDto>('/finance/supplier-bills', payload);
  },
  postSupplierBillJournal(billId: string): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>(`/finance/supplier-bills/${billId}/post`, {});
  },
  createPayment(payload: {
    direction: 'incoming' | 'outgoing';
    customer_id?: string;
    supplier_id?: string;
    project_id?: string;
    amount: string;
    currency_code: string;
    payment_method: string;
    reference_number?: string;
    notes?: string;
  }): Promise<PaymentDto> {
    return apiClient.post<PaymentDto>('/finance/payments', payload);
  },
  allocatePayment(
    paymentId: string,
    payload: { target_type: 'customer_invoice' | 'supplier_bill'; target_id: string; allocated_amount: string },
  ): Promise<{ id: string }> {
    return apiClient.post<{ id: string }>(`/finance/payments/${paymentId}/allocate`, payload);
  },
  postPaymentJournal(paymentId: string): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>(`/finance/payments/${paymentId}/post`, {});
  },
  createExpense(payload: {
    category_id?: string;
    project_id?: string;
    amount: string;
    currency_code: string;
    description: string;
    reference_number?: string;
  }): Promise<ExpenseDto> {
    return apiClient.post<ExpenseDto>('/finance/expenses', payload);
  },
  postExpenseJournal(expenseId: string): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>(`/finance/expenses/${expenseId}/post`, {});
  },
  createBankTransaction(payload: {
    bank_account_id?: string;
    cash_account_id?: string;
    tx_type: 'deposit' | 'withdrawal' | 'transfer' | 'charge';
    tx_date: string;
    amount: string;
    currency_code: string;
    description: string;
    reference_number?: string;
  }): Promise<BankTransactionDto> {
    return apiClient.post<BankTransactionDto>('/finance/bank-transactions', payload);
  },
  postBankTransactionJournal(txId: string): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>(`/finance/bank-transactions/${txId}/post`, {});
  },
  getJournal(journalId: string): Promise<JournalEntryDto> {
    return apiClient.get<JournalEntryDto>(`/finance/journals/${journalId}`);
  },
  reverseJournal(journalId: string, payload: { reason: string; reversal_date?: string }): Promise<JournalEntryDto> {
    return apiClient.post<JournalEntryDto>(`/finance/journals/${journalId}/reverse`, payload);
  },
  createBudget(payload: {
    name_en: string;
    name_ar?: string;
    budget_type: 'annual' | 'monthly' | 'project' | 'cost_center';
    project_id?: string;
    cost_center_id?: string;
    currency_code: string;
    lines: { description: string; planned_amount: string }[];
  }): Promise<BudgetDto> {
    return apiClient.post<BudgetDto>('/finance/budgets', payload);
  },
  getGeneralLedger(accountId: string): Promise<GeneralLedgerDto> {
    return apiClient.get<GeneralLedgerDto>(`/finance/reports/general-ledger?account_id=${encodeURIComponent(accountId)}`);
  },
  getCashFlowStatement(): Promise<CashFlowStatementDto> {
    return apiClient.get<CashFlowStatementDto>('/finance/reports/cash-flow');
  },
  getProjectProfitability(): Promise<ProjectProfitabilityDto> {
    return apiClient.get<ProjectProfitabilityDto>('/finance/reports/project-profitability');
  },
  getBudgetVsActual(): Promise<BudgetVsActualDto> {
    return apiClient.get<BudgetVsActualDto>('/finance/reports/budget-vs-actual');
  },
  getTaxSummary(): Promise<TaxSummaryDto> {
    return apiClient.get<TaxSummaryDto>('/finance/reports/tax-summary');
  },
  getTrialBalancePdfUrl(
    lang: 'en' | 'ar' = 'en',
    params?: { from_date?: string; to_date?: string },
  ): string {
    const q = new URLSearchParams({ lang });
    if (params?.from_date) q.set('from_date', params.from_date);
    if (params?.to_date) q.set('to_date', params.to_date);
    return `${API_CONFIG.baseUrl}/finance/reports/trial-balance/pdf?${q.toString()}`;
  },
  getStatementsSummaryPdfUrl(
    lang: 'en' | 'ar' = 'en',
    params?: { from_date?: string; to_date?: string },
  ): string {
    const q = new URLSearchParams({ lang });
    if (params?.from_date) q.set('from_date', params.from_date);
    if (params?.to_date) q.set('to_date', params.to_date);
    return `${API_CONFIG.baseUrl}/finance/reports/statements/pdf?${q.toString()}`;
  },
  async downloadReportPdf(
    report: 'trial-balance' | 'statements',
    lang: 'en' | 'ar',
    accessToken: string | null,
    params?: { from_date?: string; to_date?: string },
  ): Promise<{ url: string; filename: string; bytes: ArrayBuffer }> {
    const url =
      report === 'trial-balance'
        ? this.getTrialBalancePdfUrl(lang, params)
        : this.getStatementsSummaryPdfUrl(lang, params);
    const filename =
      report === 'trial-balance'
        ? `trial-balance-${lang}.pdf`
        : `financial-statements-${lang}.pdf`;
    const headers: Record<string, string> = { Accept: 'application/pdf' };
    if (accessToken) {
      headers.Authorization = `Bearer ${accessToken}`;
    }
    const response = await fetch(url, { method: 'GET', headers });
    if (!response.ok) {
      throw new ApiError(
        `PDF export failed with status ${response.status}`,
        response.status,
        response.status === 403 ? 'FORBIDDEN' : 'HTTP_ERROR',
      );
    }
    const bytes = await response.arrayBuffer();
    return { url, filename, bytes };
  },
};
