import { apiClient } from './apiClient';

export interface UnitOfMeasureDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
}

export interface MaterialDto {
  id: string;
  company_id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
  description: string | null;
  specifications: string | null;
  category_id: string | null;
  subcategory: string | null;
  unit_id: string;
  unit_code: string | null;
  brand: string | null;
  model_ref: string | null;
  sku: string | null;
  barcode: string | null;
  default_wastage_percent: string;
  low_stock_threshold: string;
  is_active: boolean;
  deleted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MaterialListDto {
  items: MaterialDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface SupplierDto {
  id: string;
  company_id: string;
  code: string;
  name: string;
  name_ar: string | null;
  category: string | null;
  tax_number: string | null;
  registration_number: string | null;
  phone: string | null;
  email: string | null;
  address: string | null;
  payment_terms: string | null;
  notes: string | null;
  is_active: boolean;
  deleted_at: string | null;
  avg_rating: string | null;
  created_at: string;
  updated_at: string;
}

export interface SupplierListDto {
  items: SupplierDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface SupplierPriceDto {
  id: string;
  material_id: string;
  material_code: string | null;
  material_name_en: string | null;
  supplier_id: string | null;
  supplier_name: string | null;
  currency_code: string;
  unit_price: string;
  min_order_quantity: string | null;
  source: string | null;
  notes: string | null;
  effective_from: string;
  effective_to: string | null;
  is_active: boolean;
  created_at: string;
}

export interface WarehouseDto {
  id: string;
  company_id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
  address: string | null;
  location: string | null;
  phone: string | null;
  email: string | null;
  is_active: boolean;
}

export interface InventoryBalanceDto {
  id: string;
  warehouse_id: string;
  warehouse_code: string | null;
  warehouse_name_en: string | null;
  material_id: string;
  material_code: string | null;
  material_name_en: string | null;
  quantity: string;
  avg_unit_cost: string;
  stock_value: string;
  currency_code: string;
  low_stock_threshold: string | null;
  is_low_stock: boolean;
  updated_at: string;
}

export interface InventorySummaryDto {
  total_materials_in_stock: number;
  total_warehouses: number;
  low_stock_items_count: number;
  total_valuation_by_currency: Record<string, string>;
}

export interface StockMovementDto {
  id: string;
  movement_number: string;
  movement_type: string;
  warehouse_id: string;
  warehouse_code: string | null;
  related_warehouse_id: string | null;
  material_id: string;
  material_code: string | null;
  supplier_id: string | null;
  project_id: string | null;
  reverses_movement_id: string | null;
  quantity: string;
  unit_cost: string;
  total_cost: string;
  currency_code: string;
  reference_number: string | null;
  reason: string | null;
  notes: string | null;
  idempotency_key: string;
  occurred_at: string;
  created_at: string;
}

export const materialsService = {
  listUoms() {
    return apiClient.get<UnitOfMeasureDto[]>('/units-of-measure');
  },
  createUom(payload: { code: string; name_en: string; name_ar?: string }) {
    return apiClient.post<UnitOfMeasureDto>('/units-of-measure', payload);
  },

  listMaterials(params?: { page?: number; page_size?: number; search?: string; include_archived?: boolean }) {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.search) q.set('search', params.search);
    if (params?.include_archived) q.set('include_archived', 'true');
    const qs = q.toString();
    return apiClient.get<MaterialListDto>(`/materials${qs ? `?${qs}` : ''}`);
  },
  getMaterial(id: string) {
    return apiClient.get<MaterialDto>(`/materials/${id}`);
  },
  createMaterial(payload: {
    code?: string;
    name_en: string;
    name_ar?: string;
    unit_id: string;
    brand?: string;
    description?: string;
    default_wastage_percent?: string;
    low_stock_threshold?: string;
  }) {
    return apiClient.post<MaterialDto>('/materials', payload);
  },
  updateMaterial(id: string, payload: Record<string, unknown>) {
    return apiClient.patch<MaterialDto>(`/materials/${id}`, payload);
  },
  archiveMaterial(id: string) {
    return apiClient.post<MaterialDto>(`/materials/${id}/archive`, {});
  },
  restoreMaterial(id: string) {
    return apiClient.post<MaterialDto>(`/materials/${id}/restore`, {});
  },

  listSuppliers(params?: { page?: number; page_size?: number; search?: string; include_archived?: boolean }) {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.search) q.set('search', params.search);
    if (params?.include_archived) q.set('include_archived', 'true');
    const qs = q.toString();
    return apiClient.get<SupplierListDto>(`/suppliers${qs ? `?${qs}` : ''}`);
  },
  getSupplier(id: string) {
    return apiClient.get<SupplierDto>(`/suppliers/${id}`);
  },
  createSupplier(payload: {
    code?: string;
    name: string;
    name_ar?: string;
    phone?: string;
    email?: string;
    address?: string;
    category?: string;
    payment_terms?: string;
  }) {
    return apiClient.post<SupplierDto>('/suppliers', payload);
  },
  updateSupplier(id: string, payload: Record<string, unknown>) {
    return apiClient.patch<SupplierDto>(`/suppliers/${id}`, payload);
  },
  archiveSupplier(id: string) {
    return apiClient.post<SupplierDto>(`/suppliers/${id}/archive`, {});
  },
  restoreSupplier(id: string) {
    return apiClient.post<SupplierDto>(`/suppliers/${id}/restore`, {});
  },

  listSupplierPrices(params?: { material_id?: string; supplier_id?: string }) {
    const q = new URLSearchParams();
    if (params?.material_id) q.set('material_id', params.material_id);
    if (params?.supplier_id) q.set('supplier_id', params.supplier_id);
    const qs = q.toString();
    return apiClient.get<SupplierPriceDto[]>(`/supplier-prices${qs ? `?${qs}` : ''}`);
  },
  createSupplierPrice(payload: {
    material_id: string;
    supplier_id?: string;
    currency_code: string;
    unit_price: string;
    effective_from: string;
    source?: string;
  }) {
    return apiClient.post<SupplierPriceDto>('/supplier-prices', payload);
  },

  listWarehouses() {
    return apiClient.get<WarehouseDto[]>('/warehouses');
  },
  createWarehouse(payload: {
    code: string;
    name_en: string;
    name_ar?: string;
    location?: string;
    address?: string;
    phone?: string;
  }) {
    return apiClient.post<WarehouseDto>('/warehouses', payload);
  },

  getInventorySummary() {
    return apiClient.get<InventorySummaryDto>('/inventory/summary');
  },
  listBalances(params?: { warehouse_id?: string; material_id?: string }) {
    const q = new URLSearchParams();
    if (params?.warehouse_id) q.set('warehouse_id', params.warehouse_id);
    if (params?.material_id) q.set('material_id', params.material_id);
    const qs = q.toString();
    return apiClient.get<InventoryBalanceDto[]>(`/inventory/balances${qs ? `?${qs}` : ''}`);
  },
  listMovements(params?: { warehouse_id?: string; material_id?: string; project_id?: string }) {
    const q = new URLSearchParams();
    if (params?.warehouse_id) q.set('warehouse_id', params.warehouse_id);
    if (params?.material_id) q.set('material_id', params.material_id);
    if (params?.project_id) q.set('project_id', params.project_id);
    const qs = q.toString();
    return apiClient.get<StockMovementDto[]>(`/inventory/movements${qs ? `?${qs}` : ''}`);
  },
  receiveStock(payload: {
    warehouse_id: string;
    material_id: string;
    supplier_id?: string;
    quantity: string;
    unit_cost: string;
    currency_code: string;
    reference_number?: string;
    idempotency_key: string;
  }) {
    return apiClient.post<StockMovementDto>('/inventory/receipts', payload);
  },
  issueStock(payload: {
    warehouse_id: string;
    material_id: string;
    project_id?: string;
    quantity: string;
    reason?: string;
    idempotency_key: string;
  }) {
    return apiClient.post<StockMovementDto>('/inventory/issues', payload);
  },
  transferStock(payload: {
    from_warehouse_id: string;
    to_warehouse_id: string;
    material_id: string;
    quantity: string;
    idempotency_key: string;
  }) {
    return apiClient.post<StockMovementDto[]>('/inventory/transfers', payload);
  },
  adjustStock(payload: {
    warehouse_id: string;
    material_id: string;
    direction: 'in' | 'out';
    quantity: string;
    unit_cost?: string;
    currency_code?: string;
    reason: string;
    idempotency_key: string;
  }) {
    return apiClient.post<StockMovementDto>('/inventory/adjustments', payload);
  },
  reverseMovement(movementId: string, payload: { reason: string; idempotency_key: string }) {
    return apiClient.post<StockMovementDto>(`/inventory/movements/${movementId}/reverse`, payload);
  },
};
