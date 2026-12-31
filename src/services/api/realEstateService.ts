import { apiClient } from './apiClient';

export interface UnitTypeDto {
  id: string;
  code: string;
  name_en: string;
  name_ar: string | null;
}

export interface PropertyUnitDto {
  id: string;
  development_project_id: string;
  unit_code: string;
  area_sqm: string;
  currency_code: string;
  list_price: string;
  price_per_sqm: string;
  status: string;
  created_at: string;
}

export interface UnitPriceHistoryDto {
  id: string;
  unit_id: string;
  currency_code: string;
  unit_price: string;
  price_per_sqm: string | null;
  reason: string | null;
  effective_from: string;
}

export interface AvailabilitySummaryDto {
  total_units: number;
  available_units: number;
  reserved_units: number;
  sold_units: number;
  other_units: number;
}

export interface UnitReservationDto {
  id: string;
  unit_id: string;
  customer_id: string;
  currency_code: string;
  reservation_amount: string;
  reserved_at: string;
  expires_at: string | null;
  status: string;
}

export interface PropertySaleDto {
  id: string;
  unit_id: string;
  customer_id: string;
  contract_number: string;
  currency_code: string;
  amount: string;
  down_payment_amount: string;
  sale_date: string;
  status: string;
}

export interface UnitHandoverDto {
  id: string;
  handover_number: string;
  unit_id: string;
  sale_id: string | null;
  customer_id: string;
  planned_handover_date: string | null;
  actual_handover_date: string | null;
  status: string;
  rejection_reason: string | null;
}

export const realEstateService = {
  listUnits(params?: { development_project_id?: string; status?: string }) {
    const q = new URLSearchParams();
    if (params?.development_project_id) {
      q.set('development_project_id', params.development_project_id);
    }
    if (params?.status) q.set('status', params.status);
    const qs = q.toString();
    return apiClient.get<PropertyUnitDto[]>(`/units${qs ? `?${qs}` : ''}`);
  },
  getAvailability(developmentProjectId?: string) {
    return apiClient.get<AvailabilitySummaryDto>(
      `/real-estate/availability${developmentProjectId ? `?development_project_id=${developmentProjectId}` : ''}`,
    );
  },
  listPriceHistory(unitId: string) {
    return apiClient.get<UnitPriceHistoryDto[]>(`/units/${unitId}/price-history`);
  },
  listReservations() {
    return apiClient.get<UnitReservationDto[]>('/reservations');
  },
  cancelReservation(id: string) {
    return apiClient.post<UnitReservationDto>(`/reservations/${id}/cancel`, {});
  },
  listSales() {
    return apiClient.get<PropertySaleDto[]>('/property-sales');
  },
  listHandovers() {
    return apiClient.get<UnitHandoverDto[]>('/handovers');
  },
  completeHandover(id: string) {
    return apiClient.post<UnitHandoverDto>(`/handovers/${id}/complete`, {});
  },
  listDevelopmentProjects() {
    return apiClient.get<{ id: string; project_id: string; code: string; name: string; status: string }[]>(
      '/development-projects',
    );
  },
  createUnit(payload: {
    development_project_id: string;
    unit_code: string;
    area_sqm: string;
    currency_code: string;
    list_price: string;
  }) {
    return apiClient.post<PropertyUnitDto>('/units', payload);
  },
  createReservation(payload: {
    unit_id: string;
    customer_id: string;
    currency_code: string;
    reservation_amount: string;
    expires_at?: string;
  }) {
    return apiClient.post<UnitReservationDto>('/reservations', payload);
  },
  convertReservationToSale(
    reservationId: string,
    payload: {
      unit_id: string;
      customer_id: string;
      contract_number: string;
      currency_code: string;
      amount: string;
      down_payment_amount: string;
      sale_date: string;
    },
  ) {
    return apiClient.post<PropertySaleDto>(`/reservations/${reservationId}/convert-to-sale`, payload);
  },
};
