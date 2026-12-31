import { apiClient } from './apiClient';
import { API_ENDPOINTS } from './apiConfig';
import type { GenericMessageDto, RoleSummaryDto, TokenPairDto } from './authService';

export interface CompanySettingsDto {
  base_currency_code: string;
  default_language: 'en' | 'ar';
  timezone: string;
  fiscal_year_start_month: number;
  supports_contracting: boolean;
  supports_development: boolean;
}

export interface CompanyDto {
  id: string;
  code: string;
  name_en: string;
  name_ar?: string | null;
  tax_number?: string | null;
  registration_number?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  is_active: boolean;
  settings?: CompanySettingsDto | null;
  role_code?: string | null;
  permissions: string[];
}

export interface CompanyMemberDto {
  membership_id: string;
  user_id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  role: RoleSummaryDto;
  is_active: boolean;
  joined_at: string;
}

export interface InvitationDto {
  id: string;
  company_id: string;
  email: string;
  role_id: string;
  role_code?: string | null;
  role_name_en?: string | null;
  status: string;
  expires_at: string;
  responded_at?: string | null;
  created_at: string;
  dev_invitation_token?: string | null;
}

export interface CreateCompanyPayload {
  code: string;
  name_en: string;
  name_ar?: string;
  email?: string;
  phone?: string;
  address?: string;
  base_currency_code?: string;
  default_language?: 'en' | 'ar';
}

export interface UpdateCompanyPayload {
  name_en?: string;
  name_ar?: string;
  email?: string;
  phone?: string;
  address?: string;
  base_currency_code?: string;
  default_language?: 'en' | 'ar';
}

export const companiesService = {
  listMine(): Promise<CompanyDto[]> {
    return apiClient.get<CompanyDto[]>(API_ENDPOINTS.companies.list);
  },

  create(payload: CreateCompanyPayload): Promise<CompanyDto> {
    return apiClient.post<CompanyDto>(API_ENDPOINTS.companies.create, payload);
  },

  getById(companyId: string): Promise<CompanyDto> {
    return apiClient.get<CompanyDto>(API_ENDPOINTS.companies.detail(companyId));
  },

  update(
    companyId: string,
    payload: UpdateCompanyPayload,
  ): Promise<CompanyDto> {
    return apiClient.patch<CompanyDto>(
      API_ENDPOINTS.companies.detail(companyId),
      payload,
    );
  },

  switchActive(companyId: string): Promise<TokenPairDto> {
    return apiClient.post<TokenPairDto>(
      API_ENDPOINTS.companies.switch(companyId),
    );
  },

  listRoles(companyId: string): Promise<RoleSummaryDto[]> {
    return apiClient.get<RoleSummaryDto[]>(
      API_ENDPOINTS.companies.roles(companyId),
    );
  },

  listMembers(companyId: string): Promise<CompanyMemberDto[]> {
    return apiClient.get<CompanyMemberDto[]>(
      API_ENDPOINTS.companies.members(companyId),
    );
  },

  updateMemberRole(
    companyId: string,
    membershipId: string,
    roleId: string,
  ): Promise<CompanyMemberDto> {
    return apiClient.patch<CompanyMemberDto>(
      API_ENDPOINTS.companies.memberRole(companyId, membershipId),
      { role_id: roleId },
    );
  },

  updateMemberStatus(
    companyId: string,
    membershipId: string,
    isActive: boolean,
  ): Promise<CompanyMemberDto> {
    return apiClient.patch<CompanyMemberDto>(
      API_ENDPOINTS.companies.memberStatus(companyId, membershipId),
      { is_active: isActive },
    );
  },

  listInvitations(companyId: string): Promise<InvitationDto[]> {
    return apiClient.get<InvitationDto[]>(
      API_ENDPOINTS.companies.invitations(companyId),
    );
  },

  inviteMember(
    companyId: string,
    email: string,
    roleId: string,
  ): Promise<InvitationDto> {
    return apiClient.post<InvitationDto>(
      API_ENDPOINTS.companies.invitations(companyId),
      { email, role_id: roleId },
    );
  },

  acceptInvitation(token: string): Promise<CompanyDto> {
    return apiClient.post<CompanyDto>(API_ENDPOINTS.invitations.accept, {
      token,
    });
  },

  rejectInvitation(token: string): Promise<GenericMessageDto> {
    return apiClient.post<GenericMessageDto>(API_ENDPOINTS.invitations.reject, {
      token,
    });
  },
};
