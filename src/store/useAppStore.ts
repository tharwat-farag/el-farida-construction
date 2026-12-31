import { create } from 'zustand';

import {
  DEFAULT_COMPANY_SETTINGS,
  DEFAULT_CURRENCY,
  DEFAULT_LANGUAGE,
  STORAGE_KEYS,
} from '../constants';
import { applyLayoutDirection } from '../localization';
import {
  ApiError,
  authService,
  companiesService,
  isBackendConfigured,
  setAuthTokenProvider,
  setUnauthorizedHandler,
  type MembershipSummaryDto,
  type UserProfileDto,
} from '../services/api';
import { secureTokenStorage, storageService } from '../services/storage';
import type { CompanySettings, CurrencyCode, LanguageCode } from '../types';

export type AuthStatus =
  | 'restoring'
  | 'unauthenticated'
  | 'needs_company'
  | 'authenticated'
  | 'session_expired';

export interface AppState {
  // Authentication & multi-company context
  authStatus: AuthStatus;
  user: UserProfileDto | null;
  memberships: MembershipSummaryDto[];
  activeCompanyId: string | null;
  activePermissions: string[];
  accessToken: string | null;
  authError: string | null;
  authErrorCode: string | null;
  authErrorStatus: number | null;
  isAuthBusy: boolean;

  // Company & user preferences
  companySettings: CompanySettings;
  language: LanguageCode;
  currency: CurrencyCode;

  // Hydration & layout direction status
  isHydrated: boolean;
  isRTLRestartRequired: boolean;

  // Actions
  hydrate: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (
    fullName: string,
    email: string,
    password: string,
  ) => Promise<void>;
  logout: () => Promise<void>;
  switchCompany: (companyId: string) => Promise<void>;
  refreshProfile: () => Promise<void>;
  setLanguage: (language: LanguageCode) => Promise<void>;
  setCurrency: (currency: CurrencyCode) => Promise<void>;
  updateCompanySettings: (patch: Partial<CompanySettings>) => Promise<void>;
  clearAuthError: () => void;
  markSessionExpired: () => void;
  hasPermission: (permission: string) => boolean;
}

const isValidLanguage = (value: string | null): value is LanguageCode => {
  return value === 'en' || value === 'ar';
};

const isValidCurrency = (value: string | null): value is CurrencyCode => {
  return (
    value === 'EGP' ||
    value === 'USD' ||
    value === 'SAR' ||
    value === 'AED' ||
    value === 'EUR'
  );
};

const resolveStatusFromProfile = (
  profile: UserProfileDto,
  activeCompanyId: string | null,
): AuthStatus => {
  if (activeCompanyId && profile.memberships.some(m => m.company_id === activeCompanyId)) {
    return 'authenticated';
  }
  return 'needs_company';
};

const toErrorMessage = (error: unknown): string => {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return 'An unexpected error occurred.';
};

export const useAppStore = create<AppState>((set, get) => {
  const wireApiHandlers = () => {
    setAuthTokenProvider(() => get().accessToken);
    setUnauthorizedHandler(async () => {
      const stored = await secureTokenStorage.getTokens();
      if (!stored?.refreshToken) {
        get().markSessionExpired();
        return false;
      }

      try {
        const refreshed = await authService.refresh(stored.refreshToken);
        await secureTokenStorage.saveTokens({
          accessToken: refreshed.access_token,
          refreshToken: refreshed.refresh_token,
        });
        set({
          accessToken: refreshed.access_token,
          activeCompanyId:
            refreshed.active_company_id ?? get().activeCompanyId,
        });
        return true;
      } catch {
        await secureTokenStorage.clearTokens();
        get().markSessionExpired();
        return false;
      }
    });
  };

  wireApiHandlers();

  return {
    authStatus: 'restoring',
    user: null,
    memberships: [],
    activeCompanyId: null,
    activePermissions: [],
    accessToken: null,
    authError: null,
    authErrorCode: null,
    authErrorStatus: null,
    isAuthBusy: false,

    companySettings: DEFAULT_COMPANY_SETTINGS,
    language: DEFAULT_LANGUAGE,
    currency: DEFAULT_CURRENCY,

    isHydrated: false,
    isRTLRestartRequired: false,

    hydrate: async () => {
      const [savedLanguage, savedCurrency, savedCompanySettings] =
        await Promise.all([
          storageService.getItem(STORAGE_KEYS.language),
          storageService.getItem(STORAGE_KEYS.currency),
          storageService.getJSON<CompanySettings>(STORAGE_KEYS.companySettings),
        ]);

      const language = isValidLanguage(savedLanguage)
        ? savedLanguage
        : DEFAULT_LANGUAGE;
      const currency = isValidCurrency(savedCurrency)
        ? savedCurrency
        : DEFAULT_CURRENCY;

      const needsRestart = applyLayoutDirection(language);

      set({
        language,
        currency,
        companySettings: savedCompanySettings
          ? { ...DEFAULT_COMPANY_SETTINGS, ...savedCompanySettings }
          : DEFAULT_COMPANY_SETTINGS,
        isRTLRestartRequired: needsRestart,
      });

      if (!isBackendConfigured()) {
        set({ isHydrated: true, authStatus: 'unauthenticated' });
        return;
      }

      const stored = await secureTokenStorage.getTokens();
      if (!stored) {
        set({ isHydrated: true, authStatus: 'unauthenticated' });
        return;
      }

      set({ accessToken: stored.accessToken });
      try {
        const profile = await authService.me();
        const activeCompanyId = profile.active_company_id ?? null;
        set({
          user: profile,
          memberships: profile.memberships,
          activeCompanyId,
          activePermissions: profile.active_permissions,
          authStatus: resolveStatusFromProfile(profile, activeCompanyId),
          isHydrated: true,
          authError: null,
        });
      } catch (error) {
        if (error instanceof ApiError && error.statusCode === 401) {
          await secureTokenStorage.clearTokens();
          set({
            accessToken: null,
            isHydrated: true,
            authStatus: 'session_expired',
          });
        } else {
          set({ isHydrated: true, authStatus: 'unauthenticated' });
        }
      }
    },

    login: async (email, password) => {
      set({
        isAuthBusy: true,
        authError: null,
        authErrorCode: null,
        authErrorStatus: null,
      });
      try {
        const response = await authService.login({ email, password });
        await secureTokenStorage.saveTokens({
          accessToken: response.tokens.access_token,
          refreshToken: response.tokens.refresh_token,
        });

        const activeCompanyId =
          response.tokens.active_company_id ??
          response.user.active_company_id ??
          null;

        set({
          accessToken: response.tokens.access_token,
          user: response.user,
          memberships: response.user.memberships,
          activeCompanyId,
          activePermissions: response.user.active_permissions,
          authStatus: resolveStatusFromProfile(response.user, activeCompanyId),
          isAuthBusy: false,
          authError: null,
          authErrorCode: null,
          authErrorStatus: null,
        });
      } catch (error) {
        const code = error instanceof ApiError ? error.code : 'UNKNOWN';
        const statusCode = error instanceof ApiError ? error.statusCode : 0;
        set({
          isAuthBusy: false,
          authError: toErrorMessage(error),
          authErrorCode: code,
          authErrorStatus: statusCode,
        });
        throw error;
      }
    },

    register: async (fullName, email, password) => {
      set({ isAuthBusy: true, authError: null });
      try {
        const response = await authService.register({
          full_name: fullName,
          email,
          password,
          preferred_language: get().language,
        });
        await secureTokenStorage.saveTokens({
          accessToken: response.tokens.access_token,
          refreshToken: response.tokens.refresh_token,
        });

        set({
          accessToken: response.tokens.access_token,
          user: response.user,
          memberships: response.user.memberships,
          activeCompanyId: response.user.active_company_id ?? null,
          activePermissions: response.user.active_permissions,
          authStatus: resolveStatusFromProfile(
            response.user,
            response.user.active_company_id ?? null,
          ),
          isAuthBusy: false,
          authError: null,
        });
      } catch (error) {
        set({
          isAuthBusy: false,
          authError: toErrorMessage(error),
        });
        throw error;
      }
    },

    logout: async () => {
      const stored = await secureTokenStorage.getTokens();
      try {
        if (isBackendConfigured() && stored?.refreshToken) {
          await authService.logout(stored.refreshToken);
        }
      } catch {
        // Proceed with local cleanup even if server is unreachable.
      } finally {
        await secureTokenStorage.clearTokens();
        set({
          authStatus: 'unauthenticated',
          user: null,
          memberships: [],
          activeCompanyId: null,
          activePermissions: [],
          accessToken: null,
          authError: null,
          isAuthBusy: false,
        });
      }
    },

    switchCompany: async companyId => {
      set({ isAuthBusy: true, authError: null });
      try {
        const switched = await companiesService.switchActive(companyId);
        const stored = await secureTokenStorage.getTokens();
        if (stored) {
          await secureTokenStorage.saveTokens({
            accessToken: switched.access_token,
            refreshToken: stored.refreshToken,
          });
        }
        set({ accessToken: switched.access_token });
        const profile = await authService.me();
        set({
          user: profile,
          memberships: profile.memberships,
          activeCompanyId: companyId,
          activePermissions: profile.active_permissions,
          authStatus: 'authenticated',
          isAuthBusy: false,
          authError: null,
        });
      } catch (error) {
        set({ isAuthBusy: false, authError: toErrorMessage(error) });
        throw error;
      }
    },

    refreshProfile: async () => {
      const profile = await authService.me();
      const activeCompanyId =
        profile.active_company_id ?? get().activeCompanyId;
      set({
        user: profile,
        memberships: profile.memberships,
        activeCompanyId,
        activePermissions: profile.active_permissions,
        authStatus: resolveStatusFromProfile(profile, activeCompanyId),
      });
    },

    setLanguage: async language => {
      const needsRestart = applyLayoutDirection(language);
      set({
        language,
        isRTLRestartRequired: needsRestart,
      });
      await storageService.setItem(STORAGE_KEYS.language, language);
    },

    setCurrency: async currency => {
      set({ currency });
      await storageService.setItem(STORAGE_KEYS.currency, currency);
    },

    updateCompanySettings: async patch => {
      const updated: CompanySettings = {
        ...get().companySettings,
        ...patch,
      };
      set({ companySettings: updated });
      await storageService.setJSON(STORAGE_KEYS.companySettings, updated);
    },

    clearAuthError: () =>
      set({ authError: null, authErrorCode: null, authErrorStatus: null }),

    markSessionExpired: () => {
      set({
        authStatus: 'session_expired',
        accessToken: null,
        activePermissions: [],
      });
    },

    hasPermission: permission => get().activePermissions.includes(permission),
  };
});
