import { apiClient } from './apiClient';

export type EstimateTypeDto =
  | 'preliminary'
  | 'detailed_boq'
  | 'revised'
  | 'final';

export type EstimateStatusDto =
  | 'draft'
  | 'in_review'
  | 'approved'
  | 'rejected'
  | 'superseded';

export type FinishLevelDto =
  | 'economy'
  | 'standard'
  | 'premium'
  | 'luxury'
  | 'custom';

export type ProfitMethodDto = 'markup' | 'margin';
export type TaxBaseDto = 'selling_price' | 'pre_tax_total';
export type ComponentTypeDto =
  | 'material'
  | 'labor'
  | 'equipment'
  | 'subcontractor'
  | 'direct'
  | 'indirect'
  | 'overhead'
  | 'contingency';

export interface CostComponentDto {
  id: string;
  boq_item_id: string;
  component_type: ComponentTypeDto;
  description: string;
  unit_code: string | null;
  quantity: string;
  wastage_percent: string;
  adjusted_quantity: string | null;
  unit_rate: string;
  rental_duration: string;
  operating_cost: string;
  amount: string;
  price_source: string;
  price_effective_date: string | null;
  productivity_note: string | null;
  notes: string | null;
  display_order: number;
}

export interface BOQItemDto {
  id: string;
  revision_id: string;
  section_id: string | null;
  section_code: string;
  section_name: string;
  item_code: string;
  description: string;
  unit_code: string;
  quantity: string;
  unit_cost: string;
  total_cost: string;
  unit_selling_price: string;
  total_selling_price: string;
  has_detailed_components: boolean;
  material_unit_cost: string;
  labor_unit_cost: string;
  equipment_unit_cost: string;
  subcontractor_unit_cost: string;
  other_direct_unit_cost: string;
  display_order: number;
  specifications: string | null;
  notes: string | null;
  reference_drawing: string | null;
  components: CostComponentDto[];
}

export interface BOQSectionDto {
  id: string;
  revision_id: string;
  section_code: string;
  section_name: string;
  description: string | null;
  display_order: number;
  subtotal_cost: string;
  notes: string | null;
  items: BOQItemDto[];
}

export interface EstimateSummaryBreakdownDto {
  material_cost_total: string;
  labor_cost_total: string;
  equipment_cost_total: string;
  subcontractor_cost_total: string;
  other_direct_cost_total: string;
  direct_cost: string;
  overhead_percent: string;
  overhead_amount: string;
  contingency_percent: string;
  contingency_amount: string;
  pre_tax_total: string;
  profit_method: ProfitMethodDto;
  profit_percent: string;
  profit_amount: string;
  selling_price_before_tax: string;
  tax_applicable: boolean;
  tax_base: TaxBaseDto;
  tax_percent: string;
  tax_amount: string;
  final_total: string;
  gross_margin_percent: string;
  markup_percent: string;
}

export interface EstimateListItemDto {
  id: string;
  company_id: string;
  project_id: string;
  project_name: string | null;
  project_code: string | null;
  customer_name: string | null;
  estimate_number: string | null;
  title: string;
  estimate_type: EstimateTypeDto;
  finish_level: FinishLevelDto;
  revision_number: number;
  status: EstimateStatusDto;
  currency_code: string;
  direct_cost: string;
  total_selling_price: string;
  issue_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface EstimateListDto {
  items: EstimateListItemDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface EstimateDetailDto {
  id: string;
  company_id: string;
  project_id: string;
  project_name: string | null;
  project_code: string | null;
  customer_name: string | null;
  estimate_number: string | null;
  title: string;
  description: string | null;
  estimate_type: EstimateTypeDto;
  finish_level: FinishLevelDto;
  revision_number: number;
  status: EstimateStatusDto;
  currency_code: string;
  parent_revision_id: string | null;
  superseded_by_id: string | null;
  template_id: string | null;
  issue_date: string | null;
  valid_until: string | null;
  rejection_reason: string | null;
  notes: string | null;
  terms_and_conditions: string | null;
  breakdown: EstimateSummaryBreakdownDto;
  sections: BOQSectionDto[];
  created_at: string;
  updated_at: string;
}

export interface EstimateCreatePayload {
  project_id: string;
  title: string;
  description?: string | null;
  estimate_type?: EstimateTypeDto;
  finish_level?: FinishLevelDto;
  currency_code?: string;
  overhead_percent?: string;
  contingency_percent?: string;
  profit_method?: ProfitMethodDto;
  profit_percent?: string;
  tax_applicable?: boolean;
  tax_base?: TaxBaseDto;
  tax_percent?: string;
  notes?: string | null;
  terms_and_conditions?: string | null;
  template_id?: string | null;
}

export interface BOQTemplateDto {
  id: string;
  company_id: string;
  code: string;
  name: string;
  description: string | null;
  category: string | null;
  finish_level: FinishLevelDto;
  is_active: boolean;
  sections: Array<{
    id: string;
    section_code: string;
    section_name: string;
    display_order: number;
    items: Array<{
      id: string;
      item_code: string;
      description: string;
      unit_code: string;
      indicative_quantity: string;
    }>;
  }>;
}

export const estimatesService = {
  list(params?: {
    page?: number;
    page_size?: number;
    search?: string;
    project_id?: string;
    status?: EstimateStatusDto;
  }) {
    const query = new URLSearchParams();
    if (params?.page) query.set('page', String(params.page));
    if (params?.page_size) query.set('page_size', String(params.page_size));
    if (params?.search) query.set('search', params.search);
    if (params?.project_id) query.set('project_id', params.project_id);
    if (params?.status) query.set('status', params.status);
    const qs = query.toString();
    return apiClient.get<EstimateListDto>(`/estimates${qs ? `?${qs}` : ''}`);
  },

  getById(id: string) {
    return apiClient.get<EstimateDetailDto>(`/estimates/${id}`);
  },

  create(payload: EstimateCreatePayload) {
    return apiClient.post<EstimateDetailDto>('/estimates', payload);
  },

  calculate(id: string) {
    return apiClient.post<EstimateDetailDto>(`/estimates/${id}/calculate`, {});
  },

  approve(id: string) {
    return apiClient.post<EstimateDetailDto>(`/estimates/${id}/approve`, {});
  },

  reject(id: string, reason: string) {
    return apiClient.post<EstimateDetailDto>(`/estimates/${id}/reject`, {
      reason,
    });
  },

  revise(id: string, payload?: { title?: string; notes?: string }) {
    return apiClient.post<EstimateDetailDto>(
      `/estimates/${id}/revise`,
      payload ?? {},
    );
  },

  listRevisions(id: string) {
    return apiClient.get<EstimateListItemDto[]>(`/estimates/${id}/revisions`);
  },

  addSection(
    estimateId: string,
    payload: {
      section_code: string;
      section_name: string;
      description?: string;
      display_order?: number;
    },
  ) {
    return apiClient.post(`/estimates/${estimateId}/sections`, payload);
  },

  addItem(
    sectionId: string,
    payload: {
      item_code: string;
      description: string;
      unit_code: string;
      quantity: string;
      unit_cost: string;
      specifications?: string;
      notes?: string;
    },
  ) {
    return apiClient.post<BOQItemDto>(
      `/boq-sections/${sectionId}/items`,
      payload,
    );
  },

  updateItem(
    itemId: string,
    payload: Partial<{
      description: string;
      unit_code: string;
      quantity: string;
      unit_cost: string;
      specifications: string;
      notes: string;
    }>,
  ) {
    return apiClient.patch<BOQItemDto>(`/boq-items/${itemId}`, payload);
  },

  addComponent(
    itemId: string,
    payload: {
      component_type: ComponentTypeDto;
      description: string;
      unit_code?: string;
      quantity: string;
      wastage_percent?: string;
      unit_rate: string;
      rental_duration?: string;
      operating_cost?: string;
    },
  ) {
    return apiClient.post<CostComponentDto>(
      `/boq-items/${itemId}/components`,
      payload,
    );
  },

  listTemplates() {
    return apiClient.get<BOQTemplateDto[]>('/boq-templates');
  },
};
