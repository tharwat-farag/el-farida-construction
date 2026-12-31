import { apiClient } from './apiClient';

export interface QuotationItemDto {
  id: string;
  revision_id: string;
  item_code: string | null;
  description: string;
  unit_label: string | null;
  quantity: string;
  unit_price: string;
  discount_type: 'fixed' | 'percent';
  discount_value: string;
  discount_amount: string;
  line_total: string;
  is_optional: boolean;
}

export interface QuotationRevisionSummaryDto {
  id: string;
  quotation_id: string;
  revision_number: number;
  status: string;
  currency_code: string;
  subtotal: string;
  discount_type: string;
  discount_value: string;
  discount_amount: string;
  additional_costs: string;
  tax_applicable: boolean;
  tax_percent: string;
  tax_amount: string;
  total_amount: string;
  revision_reason: string | null;
  created_at: string;
}

export interface QuotationDetailDto {
  id: string;
  quotation_number: string;
  customer_id: string;
  customer_name: string | null;
  project_id: string;
  project_name: string | null;
  title: string | null;
  status: string;
  current_revision_number: number;
  valid_until: string | null;
  terms_and_conditions: string | null;
  current_revision: QuotationRevisionSummaryDto;
  items: QuotationItemDto[];
}

export interface QuotationListItemDto {
  id: string;
  quotation_number: string;
  customer_name: string | null;
  project_name: string | null;
  title: string | null;
  status: string;
  current_revision_number: number;
  currency_code: string;
  total_amount: string;
  valid_until: string | null;
}

export interface QuotationListDto {
  items: QuotationListItemDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ContractDto {
  id: string;
  contract_number: string;
  customer_id: string;
  customer_name: string | null;
  project_id: string;
  project_name: string | null;
  quotation_id: string | null;
  title: string;
  contract_type: string;
  status: string;
  contract_date: string;
  currency_code: string;
  contract_value: string;
  retention_percent: string;
  retention_amount: string;
  advance_payment_amount: string;
}

export interface ContractListDto {
  items: ContractDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ContractAmendmentDto {
  id: string;
  amendment_number: number;
  reason: string;
  value_delta: string;
  previous_contract_value: string;
  new_contract_value: string;
  created_at: string;
}

export interface ContractScheduleSummaryDto {
  contract_id: string;
  contract_value: string;
  scheduled_total: string;
  remaining_unallocated: string;
  is_balanced: boolean;
  currency_code: string;
  entries: Array<{
    id: string;
    sequence_number: number;
    payment_type: string;
    description: string;
    percentage: string | null;
    amount: string;
    currency_code: string;
    due_date: string | null;
    status: string;
  }>;
}

export const quotationsService = {
  list(params?: { page?: number; page_size?: number; search?: string; status?: string }) {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.search) q.set('search', params.search);
    if (params?.status) q.set('status', params.status);
    const qs = q.toString();
    return apiClient.get<QuotationListDto>(`/quotations${qs ? `?${qs}` : ''}`);
  },
  getById(id: string) {
    return apiClient.get<QuotationDetailDto>(`/quotations/${id}`);
  },
  create(payload: {
    customer_id: string;
    project_id: string;
    title: string;
    currency_code?: string;
    boq_revision_id?: string;
    tax_applicable?: boolean;
    tax_percent?: string;
  }) {
    return apiClient.post<QuotationDetailDto>('/quotations', payload);
  },
  addItem(quotationId: string, payload: {
    description: string;
    unit_label?: string;
    quantity: string;
    unit_price: string;
    discount_type?: 'fixed' | 'percent';
    discount_value?: string;
  }) {
    return apiClient.post<QuotationDetailDto>(`/quotations/${quotationId}/items`, payload);
  },
  submit(id: string) {
    return apiClient.post<QuotationDetailDto>(`/quotations/${id}/submit`, {});
  },
  approve(id: string) {
    return apiClient.post<QuotationDetailDto>(`/quotations/${id}/approve`, {});
  },
  reject(id: string, reason: string) {
    return apiClient.post<QuotationDetailDto>(`/quotations/${id}/reject`, { reason });
  },
  send(id: string) {
    return apiClient.post<QuotationDetailDto>(`/quotations/${id}/send`, {});
  },
  accept(id: string) {
    return apiClient.post<QuotationDetailDto>(`/quotations/${id}/accept`, {});
  },
  revise(id: string, reason: string) {
    return apiClient.post<QuotationDetailDto>(`/quotations/${id}/revise`, { reason });
  },
  listRevisions(id: string) {
    return apiClient.get<QuotationRevisionSummaryDto[]>(`/quotations/${id}/revisions`);
  },

  listContracts(params?: { page?: number; page_size?: number; status?: string }) {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.status) q.set('status', params.status);
    const qs = q.toString();
    return apiClient.get<ContractListDto>(`/contracts${qs ? `?${qs}` : ''}`);
  },
  getContract(id: string) {
    return apiClient.get<ContractDto>(`/contracts/${id}`);
  },
  createContractFromQuotation(payload: {
    quotation_id: string;
    title?: string;
    retention_percent?: string;
  }) {
    return apiClient.post<ContractDto>('/contracts/from-quotation', payload);
  },
  approveContract(id: string) {
    return apiClient.post<ContractDto>(`/contracts/${id}/approve`, {});
  },
  activateContract(id: string) {
    return apiClient.post<ContractDto>(`/contracts/${id}/activate`, {});
  },
  listAmendments(id: string) {
    return apiClient.get<ContractAmendmentDto[]>(`/contracts/${id}/amendments`);
  },
  getPaymentSchedule(id: string) {
    return apiClient.get<ContractScheduleSummaryDto>(`/contracts/${id}/payment-schedule`);
  },
};
