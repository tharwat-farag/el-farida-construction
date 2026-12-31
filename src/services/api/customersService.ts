import { apiClient } from './apiClient';
import { API_ENDPOINTS } from './apiConfig';

export type CustomerTypeDto = 'individual' | 'corporate';
export type CustomerStatusDto = 'lead' | 'active' | 'inactive' | 'archived';
export type CustomerSortByDto = 'name' | 'code' | 'created_at' | 'updated_at';
export type SortOrderDto = 'asc' | 'desc';

export interface CustomerDto {
  id: string;
  company_id: string;
  code: string;
  customer_type: CustomerTypeDto;
  name: string;
  display_name?: string | null;
  email?: string | null;
  phone?: string | null;
  secondary_phone?: string | null;
  country?: string | null;
  city?: string | null;
  address?: string | null;
  postal_code?: string | null;
  tax_number?: string | null;
  national_id?: string | null;
  commercial_registration?: string | null;
  category?: string | null;
  industry?: string | null;
  source?: string | null;
  status: CustomerStatusDto;
  assigned_user_id?: string | null;
  assigned_user_name?: string | null;
  notes?: string | null;
  tags?: string[] | null;
  preferred_currency_code?: string | null;
  payment_terms?: string | null;
  credit_limit?: string | number | null;
  opening_balance?: string | number | null;
  is_active: boolean;
  project_count: number;
  created_by?: string | null;
  updated_by?: string | null;
  created_at: string;
  updated_at: string;
  deleted_at?: string | null;
}

export interface CustomerListDto {
  items: CustomerDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next_page: boolean;
}

export interface CustomerSummaryDto {
  customer_id: string;
  project_count: number;
  quotation_count: number;
  payment_count: number;
  active_reservation_count: number;
  active_sale_count: number;
}

export interface CustomerProjectDto {
  id: string;
  code: string;
  name: string;
  activity: string;
  status: string;
  currency_code: string;
  budget_amount: string | number;
}

export interface CustomerActivityDto {
  id: string;
  action: string;
  actor_user_id?: string | null;
  before_data?: Record<string, unknown> | null;
  after_data?: Record<string, unknown> | null;
  created_at: string;
}

export interface CustomerQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  customer_type?: CustomerTypeDto;
  status?: CustomerStatusDto;
  category?: string;
  assigned_user_id?: string;
  include_archived?: boolean;
  sort_by?: CustomerSortByDto;
  sort_order?: SortOrderDto;
}

export interface CustomerPayload {
  code?: string;
  customer_type?: CustomerTypeDto;
  name: string;
  display_name?: string;
  email?: string;
  phone?: string;
  secondary_phone?: string;
  country?: string;
  city?: string;
  address?: string;
  postal_code?: string;
  tax_number?: string;
  national_id?: string;
  commercial_registration?: string;
  category?: string;
  industry?: string;
  source?: string;
  status?: CustomerStatusDto;
  assigned_user_id?: string | null;
  notes?: string;
  tags?: string[];
  preferred_currency_code?: string;
  payment_terms?: string;
  credit_limit?: number | null;
  opening_balance?: number | null;
}

const buildQueryString = (params: CustomerQueryParams = {}): string => {
  const parts: string[] = [];
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      parts.push(
        `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`,
      );
    }
  }
  return parts.length > 0 ? `?${parts.join('&')}` : '';
};

export const customersService = {
  list(
    params: CustomerQueryParams = {},
    signal?: AbortSignal,
  ): Promise<CustomerListDto> {
    const query = buildQueryString(params);
    return apiClient.get<CustomerListDto>(
      `${API_ENDPOINTS.customers.list}${query}`,
      { signal },
    );
  },

  getById(id: string): Promise<CustomerDto> {
    return apiClient.get<CustomerDto>(API_ENDPOINTS.customers.detail(id));
  },

  create(payload: CustomerPayload): Promise<CustomerDto> {
    return apiClient.post<CustomerDto>(API_ENDPOINTS.customers.list, payload);
  },

  update(id: string, payload: Partial<CustomerPayload>): Promise<CustomerDto> {
    return apiClient.patch<CustomerDto>(
      API_ENDPOINTS.customers.detail(id),
      payload,
    );
  },

  archive(id: string): Promise<CustomerDto> {
    return apiClient.delete<CustomerDto>(API_ENDPOINTS.customers.detail(id));
  },

  restore(id: string): Promise<CustomerDto> {
    return apiClient.post<CustomerDto>(
      `${API_ENDPOINTS.customers.detail(id)}/restore`,
    );
  },

  getSummary(id: string): Promise<CustomerSummaryDto> {
    return apiClient.get<CustomerSummaryDto>(
      `${API_ENDPOINTS.customers.detail(id)}/summary`,
    );
  },

  getProjects(id: string): Promise<CustomerProjectDto[]> {
    return apiClient.get<CustomerProjectDto[]>(
      `${API_ENDPOINTS.customers.detail(id)}/projects`,
    );
  },

  getActivity(id: string): Promise<CustomerActivityDto[]> {
    return apiClient.get<CustomerActivityDto[]>(
      `${API_ENDPOINTS.customers.detail(id)}/activity`,
    );
  },
};
