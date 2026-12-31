import type { BusinessActivity, CurrencyCode } from './common';

export type UserRole = 'owner' | 'admin' | 'engineer' | 'accountant' | 'viewer';

export interface User {
  id: string;
  fullName: string;
  email: string;
  role: UserRole;
  phone?: string;
}

export interface CompanySettings {
  nameEn: string;
  nameAr: string;
  activities: BusinessActivity[];
  defaultCurrency: CurrencyCode;
  email: string;
  phone: string;
  address: string;
}

export interface Customer {
  id: string;
  name: string;
  phone?: string;
  email?: string;
  companyName?: string;
  createdAt: string;
}

export type ProjectStatus = 'planned' | 'active' | 'on_hold' | 'completed';

export interface Project {
  id: string;
  code: string;
  name: string;
  activity: BusinessActivity;
  status: ProjectStatus;
  customerId?: string;
  currency: CurrencyCode;
  createdAt: string;
}

export type TransactionType = 'income' | 'expense';

export interface FinanceTransaction {
  id: string;
  type: TransactionType;
  category: string;
  amount: number;
  currency: CurrencyCode;
  projectId?: string;
  date: string;
  description?: string;
}
