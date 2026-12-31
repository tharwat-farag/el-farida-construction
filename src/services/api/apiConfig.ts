/**
 * API configuration for EL FARIDA CONSTRUCTION.
 *
 * Physical Android device connected through USB:
 * adb reverse tcp:8001 tcp:8001
 */

const API_BASE_URL = __DEV__
  ? 'http://127.0.0.1:8001/api/v1'
  : '';

export const API_CONFIG = {
  baseUrl: API_BASE_URL,
  timeoutMs: 15000,
  defaultHeaders: {
    Accept: 'application/json',
    'Content-Type': 'application/json',
  },
} as const;

export const API_ENDPOINTS = {
  auth: {
    register: '/auth/register',
    login: '/auth/login',
    refresh: '/auth/refresh',
    logout: '/auth/logout',
    me: '/auth/me',
    forgotPassword: '/auth/forgot-password',
    resetPassword: '/auth/reset-password',
  },
  companies: {
    list: '/companies',
    create: '/companies',
    detail: (id: string) => `/companies/${id}`,
    switch: (id: string) => `/companies/${id}/switch`,
    roles: (id: string) => `/companies/${id}/roles`,
    members: (id: string) => `/companies/${id}/members`,
    memberRole: (companyId: string, membershipId: string) =>
      `/companies/${companyId}/members/${membershipId}/role`,
    memberStatus: (companyId: string, membershipId: string) =>
      `/companies/${companyId}/members/${membershipId}/status`,
    invitations: (id: string) => `/companies/${id}/invitations`,
  },
  invitations: {
    accept: '/invitations/accept',
    reject: '/invitations/reject',
  },
  customers: {
    list: '/customers',
    detail: (id: string) => `/customers/${id}`,
  },
  projects: {
    list: '/projects',
    detail: (id: string) => `/projects/${id}`,
  },
  finance: {
    transactions: '/finance/transactions',
    summary: '/finance/summary',
  },
} as const;

export const isBackendConfigured = (): boolean => {
  return API_CONFIG.baseUrl.length > 0;
};