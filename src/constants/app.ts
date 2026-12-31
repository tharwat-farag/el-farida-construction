import type {
  CompanySettings,
  CurrencyCode,
  CurrencyOption,
  LanguageCode,
  LanguageOption,
} from '../types';

export const APP_CONFIG = {
  brandName: 'EL FARIDA',
  brandSubtitle: 'CONSTRUCTION',
  fullBrandNameEn: 'EL FARIDA CONSTRUCTION',
  fullBrandNameAr: 'الفريدة للمقاولات والتطوير العقاري',
  version: '0.0.1',
} as const;

export const STORAGE_KEYS = {
  language: '@elfarida/language',
  currency: '@elfarida/currency',
  companySettings: '@elfarida/company_settings',
  previewSession: '@elfarida/preview_session',
} as const;

export const DEFAULT_LANGUAGE: LanguageCode = 'en';
export const DEFAULT_CURRENCY: CurrencyCode = 'EGP';

export const SUPPORTED_LANGUAGES: readonly LanguageOption[] = [
  {
    code: 'en',
    label: 'English',
    nativeLabel: 'English',
    direction: 'ltr',
  },
  {
    code: 'ar',
    label: 'Arabic',
    nativeLabel: 'العربية',
    direction: 'rtl',
  },
] as const;

export const SUPPORTED_CURRENCIES: readonly CurrencyOption[] = [
  {
    code: 'EGP',
    symbol: 'EGP',
    nameEn: 'Egyptian Pound',
    nameAr: 'جنيه مصري',
    decimals: 2,
  },
  {
    code: 'USD',
    symbol: '$',
    nameEn: 'US Dollar',
    nameAr: 'دولار أمريكي',
    decimals: 2,
  },
  {
    code: 'SAR',
    symbol: 'SAR',
    nameEn: 'Saudi Riyal',
    nameAr: 'ريال سعودي',
    decimals: 2,
  },
  {
    code: 'AED',
    symbol: 'AED',
    nameEn: 'UAE Dirham',
    nameAr: 'درهم إماراتي',
    decimals: 2,
  },
  {
    code: 'EUR',
    symbol: '€',
    nameEn: 'Euro',
    nameAr: 'يورو',
    decimals: 2,
  },
] as const;

export const DEFAULT_COMPANY_SETTINGS: CompanySettings = {
  nameEn: APP_CONFIG.fullBrandNameEn,
  nameAr: APP_CONFIG.fullBrandNameAr,
  activities: ['contracting', 'development'],
  defaultCurrency: DEFAULT_CURRENCY,
  email: '',
  phone: '',
  address: '',
};
