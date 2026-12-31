import { apiClient } from './apiClient';

export type MaterialRequestPriorityDto = 'low' | 'medium' | 'high' | 'urgent';
export type MaterialRequestStatusDto =
  | 'draft'
  | 'submitted'
  | 'partially_approved'
  | 'approved'
  | 'rejected'
  | 'returned'
  | 'cancelled';

export interface MaterialRequestLineDto {
  id: string;
  material_id: string;
  unit_id: string;
  boq_item_id?: string | null;
  requested_qty: string;
  approved_qty: string;
  ordered_qty: string;
  line_status: string;
  notes?: string | null;
}

export interface MaterialRequestHistoryDto {
  id: string;
  from_status?: string | null;
  to_status: string;
  changed_by_id?: string | null;
  reason?: string | null;
  changed_at: string;
}

export interface MaterialRequestSummaryDto {
  id: string;
  request_number: string;
  project_id: string;
  site_id?: string | null;
  requested_by_id: string;
  required_date?: string | null;
  priority: MaterialRequestPriorityDto;
  status: MaterialRequestStatusDto;
  justification?: string | null;
  notes?: string | null;
  submitted_at?: string | null;
  approved_by_id?: string | null;
  approved_at?: string | null;
  rejected_by_id?: string | null;
  rejected_at?: string | null;
  rejection_reason?: string | null;
  returned_by_id?: string | null;
  returned_at?: string | null;
  return_reason?: string | null;
  line_count: number;
  created_at: string;
  updated_at: string;
}

export interface MaterialRequestDetailDto extends MaterialRequestSummaryDto {
  lines: MaterialRequestLineDto[];
  history: MaterialRequestHistoryDto[];
}

export interface MaterialRequestListDto {
  items: MaterialRequestSummaryDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface POLineDto {
  id: string;
  material_request_line_id?: string | null;
  material_id: string;
  description?: string | null;
  ordered_qty: string;
  received_qty: string;
  unit_price: string;
  line_total: string;
}

export interface PurchaseOrderDto {
  id: string;
  po_number: string;
  supplier_id: string;
  project_id?: string | null;
  material_request_id?: string | null;
  order_date: string;
  expected_delivery_date?: string | null;
  currency_code: string;
  total_amount: string;
  status: string;
  notes?: string | null;
  lines: POLineDto[];
}

export interface GRNLineDto {
  id: string;
  po_line_id: string;
  material_id: string;
  received_qty: string;
  unit_cost: string;
  stock_movement_id?: string | null;
}

export interface GoodsReceiptDto {
  id: string;
  grn_number: string;
  po_id: string;
  warehouse_id: string;
  receipt_date: string;
  notes?: string | null;
  created_at: string;
  lines: GRNLineDto[];
}

export interface ProjectMaterialCostLineDto {
  material_id: string;
  material_code: string;
  material_name_en: string;
  material_name_ar?: string | null;
  currency_code: string;
  mr_requested_qty: string;
  mr_approved_qty: string;
  mr_ordered_qty: string;
  po_ordered_qty: string;
  po_ordered_amount: string;
  po_received_qty: string;
  po_received_amount: string;
  issued_qty: string;
  issued_cost: string;
  reversed_qty: string;
  reversed_cost: string;
  net_consumed_qty: string;
  net_consumed_cost: string;
}

export interface ProjectMaterialCurrencyTotalDto {
  currency_code: string;
  po_ordered_amount: string;
  po_received_amount: string;
  issued_cost: string;
  reversed_cost: string;
  net_consumed_cost: string;
}

export interface ProjectMaterialCostSummaryDto {
  project_id: string;
  from_date?: string | null;
  to_date?: string | null;
  mr_count: number;
  po_count: number;
  grn_count: number;
  issue_movement_count: number;
  reversal_movement_count: number;
  totals_by_currency: ProjectMaterialCurrencyTotalDto[];
  materials: ProjectMaterialCostLineDto[];
}

export interface MRListQueryParams {
  project_id?: string;
  site_id?: string;
  status?: MaterialRequestStatusDto;
  page?: number;
  page_size?: number;
}

const buildQuery = (params?: Record<string, string | number | undefined>): string => {
  if (!params) {
    return '';
  }
  const pairs: string[] = [];
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== '') {
      pairs.push(`${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`);
    }
  }
  return pairs.length > 0 ? `?${pairs.join('&')}` : '';
};

export const procurementService = {
  listMaterialRequests(params?: MRListQueryParams): Promise<MaterialRequestListDto> {
    const qs = buildQuery(params as Record<string, string | number | undefined>);
    return apiClient.get<MaterialRequestListDto>(`/procurement/material-requests${qs}`);
  },

  getMaterialRequest(id: string): Promise<MaterialRequestDetailDto> {
    return apiClient.get<MaterialRequestDetailDto>(`/procurement/material-requests/${id}`);
  },

  createMaterialRequest(payload: {
    project_id: string;
    site_id?: string;
    required_date?: string;
    priority?: MaterialRequestPriorityDto;
    justification?: string;
    notes?: string;
    idempotency_key?: string;
    lines: {
      material_id: string;
      requested_qty: string;
      notes?: string;
    }[];
  }): Promise<MaterialRequestDetailDto> {
    return apiClient.post<MaterialRequestDetailDto>(
      '/procurement/material-requests',
      payload,
    );
  },

  convertMaterialRequestToPO(
    mrId: string,
    payload: {
      supplier_id: string;
      order_date: string;
      expected_delivery_date?: string;
      currency_code: string;
      idempotency_key?: string;
      notes?: string;
      lines: {
        mr_line_id: string;
        ordered_qty: string;
        unit_price: string;
        description?: string;
      }[];
    },
  ): Promise<PurchaseOrderDto> {
    return apiClient.post<PurchaseOrderDto>(
      `/procurement/material-requests/${mrId}/convert-to-po`,
      payload,
    );
  },

  submitMaterialRequest(id: string): Promise<MaterialRequestDetailDto> {
    return apiClient.post<MaterialRequestDetailDto>(`/procurement/material-requests/${id}/submit`);
  },

  approveMaterialRequest(
    id: string,
    payload: { lines?: { line_id: string; approved_qty: string; notes?: string }[]; notes?: string },
  ): Promise<MaterialRequestDetailDto> {
    return apiClient.post<MaterialRequestDetailDto>(
      `/procurement/material-requests/${id}/approve`,
      payload,
    );
  },

  rejectMaterialRequest(id: string, reason: string): Promise<MaterialRequestDetailDto> {
    return apiClient.post<MaterialRequestDetailDto>(
      `/procurement/material-requests/${id}/reject`,
      { reason },
    );
  },

  returnMaterialRequest(id: string, reason: string): Promise<MaterialRequestDetailDto> {
    return apiClient.post<MaterialRequestDetailDto>(
      `/procurement/material-requests/${id}/return`,
      { reason },
    );
  },

  listPurchaseOrders(params?: {
    project_id?: string;
    supplier_id?: string;
    material_request_id?: string;
    status?: string;
  }): Promise<PurchaseOrderDto[]> {
    const qs = buildQuery(params as Record<string, string | number | undefined>);
    return apiClient.get<PurchaseOrderDto[]>(`/procurement/purchase-orders${qs}`);
  },

  getPurchaseOrder(id: string): Promise<PurchaseOrderDto> {
    return apiClient.get<PurchaseOrderDto>(`/procurement/purchase-orders/${id}`);
  },

  approvePurchaseOrder(id: string): Promise<PurchaseOrderDto> {
    return apiClient.post<PurchaseOrderDto>(`/procurement/purchase-orders/${id}/approve`);
  },

  cancelPurchaseOrder(id: string, reason?: string): Promise<PurchaseOrderDto> {
    return apiClient.post<PurchaseOrderDto>(
      `/procurement/purchase-orders/${id}/cancel`,
      reason ? { reason } : {},
    );
  },

  listGoodsReceipts(params?: {
    po_id?: string;
    warehouse_id?: string;
  }): Promise<GoodsReceiptDto[]> {
    const qs = buildQuery(params as Record<string, string | number | undefined>);
    return apiClient.get<GoodsReceiptDto[]>(`/procurement/goods-receipts${qs}`);
  },

  receivePurchaseOrder(
    poId: string,
    payload: {
      warehouse_id: string;
      receipt_date: string;
      idempotency_key?: string;
      notes?: string;
      lines: {
        po_line_id: string;
        received_qty: string;
      }[];
    },
  ): Promise<GoodsReceiptDto> {
    return apiClient.post<GoodsReceiptDto>(
      `/procurement/purchase-orders/${poId}/receive`,
      payload,
    );
  },

  getProjectMaterialCostSummary(
    projectId: string,
    params?: { from_date?: string; to_date?: string },
  ): Promise<ProjectMaterialCostSummaryDto> {
    const qs = buildQuery(params as Record<string, string | number | undefined>);
    return apiClient.get<ProjectMaterialCostSummaryDto>(
      `/procurement/projects/${projectId}/material-cost-summary${qs}`,
    );
  },
};
