export type LanguageCode = 'en' | 'ar';

export type LayoutDirection = 'ltr' | 'rtl';

export type CurrencyCode = 'EGP' | 'USD' | 'SAR' | 'AED' | 'EUR';

export type BusinessActivity = 'contracting' | 'development';

export interface ApiResponse<T> {
  data: T;
  message?: string;
  success: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  hasNextPage: boolean;
}

export interface AsyncState<T> {
  data: T | null;
  isLoading: boolean;
  error: string | null;
}

export interface CurrencyOption {
  code: CurrencyCode;
  symbol: string;
  nameEn: string;
  nameAr: string;
  decimals: number;
}

export interface LanguageOption {
  code: LanguageCode;
  label: string;
  nativeLabel: string;
  direction: LayoutDirection;
}
