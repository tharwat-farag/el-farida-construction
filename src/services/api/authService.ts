import { apiClient } from './apiClient';
import { API_ENDPOINTS } from './apiConfig';

export interface RoleSummaryDto {
  id: string;
  code: string;
  name_en: string;
  name_ar?: string | null;
  description?: string | null;
  is_system: boolean;
}

export interface MembershipSummaryDto {
  membership_id: string;
  company_id: string;
  company_code: string;
  company_name_en: string;
  company_name_ar?: string | null;
  role_code: string;
  role_name_en: string;
  role_name_ar?: string | null;
  is_active: boolean;
  permissions: string[];
}

export interface UserProfileDto {
  id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  preferred_language: string;
  is_active: boolean;
  last_login_at?: string | null;
  active_company_id?: string | null;
  active_permissions: string[];
  memberships: MembershipSummaryDto[];
}

export interface TokenPairDto {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  active_company_id?: string | null;
}

export interface AuthResponseDto {
  tokens: TokenPairDto;
  user: UserProfileDto;
}

export interface GenericMessageDto {
  success: boolean;
  message: string;
  dev_token?: string | null;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
  preferred_language?: 'en' | 'ar';
}

export interface LoginPayload {
  email: string;
  password: string;
  device_name?: string;
}

export const authService = {
  register(payload: RegisterPayload): Promise<AuthResponseDto> {
    return apiClient.post<AuthResponseDto>(API_ENDPOINTS.auth.register, payload, {
      skipAuth: true,
    });
  },

  login(payload: LoginPayload): Promise<AuthResponseDto> {
    return apiClient.post<AuthResponseDto>(API_ENDPOINTS.auth.login, payload, {
      skipAuth: true,
    });
  },

  refresh(refreshToken: string): Promise<TokenPairDto> {
    return apiClient.post<TokenPairDto>(
      API_ENDPOINTS.auth.refresh,
      { refresh_token: refreshToken },
      { skipAuth: true },
    );
  },

  logout(refreshToken: string | null): Promise<GenericMessageDto> {
    return apiClient.post<GenericMessageDto>(
      API_ENDPOINTS.auth.logout,
      { refresh_token: refreshToken },
      { skipAuth: true },
    );
  },

  me(): Promise<UserProfileDto> {
    return apiClient.get<UserProfileDto>(API_ENDPOINTS.auth.me);
  },

  forgotPassword(email: string): Promise<GenericMessageDto> {
    return apiClient.post<GenericMessageDto>(
      API_ENDPOINTS.auth.forgotPassword,
      { email },
      { skipAuth: true },
    );
  },

  resetPassword(
    token: string,
    newPassword: string,
  ): Promise<GenericMessageDto> {
    return apiClient.post<GenericMessageDto>(
      API_ENDPOINTS.auth.resetPassword,
      { token, new_password: newPassword },
      { skipAuth: true },
    );
  },
};
