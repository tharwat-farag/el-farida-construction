import type { BottomTabScreenProps } from '@react-navigation/bottom-tabs';
import type { NavigatorScreenParams } from '@react-navigation/native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';

export type AuthStackParamList = {
  Login: undefined;
  Register: undefined;
  ForgotPassword: undefined;
  ResetPassword: { email?: string; devToken?: string } | undefined;
  SessionExpired: undefined;
};

export type CompanyStackParamList = {
  CompanySelection: undefined;
  CreateCompany: undefined;
};

export type MainTabParamList = {
  Dashboard: undefined;
  Projects: undefined;
  Customers: undefined;
  Finance: undefined;
  Settings: undefined;
};

export type MainStackParamList = {
  Tabs: NavigatorScreenParams<MainTabParamList>;
  CompanySelection: undefined;
  CreateCompany: undefined;
  CompanyProfile: undefined;
  CompanyMembers: undefined;
  InviteMember: undefined;
  RoleAssignment: { membershipId: string; memberName: string; currentRoleId: string };
  AccountProfile: undefined;
  CustomerDetails: { customerId: string };
  CustomerForm: { customerId?: string } | undefined;
  ProjectDetails: { projectId: string };
  ProjectForm: { projectId?: string; customerId?: string } | undefined;
  ProjectMembers: { projectId: string; projectName: string };
  Estimates: { projectId?: string } | undefined;
  EstimateDetails: { estimateId: string };
  EstimateForm: { projectId?: string; templateId?: string } | undefined;
  BOQTemplates: undefined;
  Materials: undefined;
  MaterialDetails: { materialId: string };
  MaterialForm: { materialId?: string } | undefined;
  Suppliers: undefined;
  SupplierDetails: { supplierId: string };
  SupplierForm: { supplierId?: string } | undefined;
  SupplierPrices: { materialId?: string; supplierId?: string } | undefined;
  Warehouses: undefined;
  WarehouseDetails: { warehouseId: string };
  InventoryOverview: undefined;
  InventoryDetails: { warehouseId?: string; materialId?: string };
  StockMovements: { warehouseId?: string; materialId?: string } | undefined;
  StockMovementForm: { mode?: 'receipt' | 'issue' | 'transfer' | 'adjustment' } | undefined;
  Quotations: undefined;
  QuotationDetails: { quotationId: string };
  QuotationForm: { customerId?: string; projectId?: string; boqRevisionId?: string } | undefined;
  QuotationItems: { quotationId: string };
  QuotationApproval: { quotationId: string };
  QuotationRevisions: { quotationId: string };
  QuotationPreview: { quotationId: string };
  Contracts: undefined;
  ContractDetails: { contractId: string };
  ContractForm: { quotationId?: string } | undefined;
  ContractApproval: { contractId: string };
  ContractAmendments: { contractId: string };
  ContractPaymentSchedule: { contractId: string };
  Sites: undefined;
  Tasks: undefined;
  DailyReports: undefined;
  Workforce: undefined;
  Equipment: undefined;
  Inspections: undefined;
  HSERecords: undefined;
  Milestones: undefined;
  Units: undefined;
  Reservations: undefined;
  PropertySales: undefined;
  Handovers: undefined;
  UnitAvailability: undefined;
  ChartOfAccounts: undefined;
  JournalEntries: undefined;
  AccountingPeriods: undefined;
  CashBankAccounts: undefined;
  CustomerInvoices: undefined;
  SupplierBills: undefined;
  ExpensesList: undefined;
  BudgetsList: undefined;
  FinanceReports: undefined;
  JournalEntryForm: undefined;
  InvoiceForm: undefined;
  SupplierBillForm: undefined;
  PaymentForm: undefined;
  ExpenseForm: undefined;
  BudgetForm: undefined;
  CostCenters: undefined;
  UnitForm: undefined;
  ReservationForm: undefined;
  ConvertReservationToSale: {
    reservationId: string;
    unitId: string;
    customerId: string;
    currencyCode: string;
    reservationAmount: string;
  };
  PaymentAllocation: undefined;
  BankTransactionForm: undefined;
  MaterialRequests: { projectId?: string } | undefined;
  MaterialRequestDetails: { mrId: string };
  MaterialRequestForm: { projectId: string };
  ConvertMRToPO: { mrId: string };
  ProjectMaterialCostSummary: { projectId: string; projectName?: string };
  PurchaseOrders: { projectId?: string } | undefined;
  PurchaseOrderDetails: { poId: string };
  ReceivePO: { poId: string };
  GoodsReceipts: { poId?: string } | undefined;
  Diagnostics: undefined;
};

export type RootStackParamList = {
  Auth: NavigatorScreenParams<AuthStackParamList>;
  CompanySetup: NavigatorScreenParams<CompanyStackParamList>;
  Main: NavigatorScreenParams<MainStackParamList>;
};

export type AuthStackScreenProps<T extends keyof AuthStackParamList> =
  NativeStackScreenProps<AuthStackParamList, T>;

export type CompanyStackScreenProps<T extends keyof CompanyStackParamList> =
  NativeStackScreenProps<CompanyStackParamList, T>;

export type MainStackScreenProps<T extends keyof MainStackParamList> =
  NativeStackScreenProps<MainStackParamList, T>;

export type MainTabScreenProps<T extends keyof MainTabParamList> =
  BottomTabScreenProps<MainTabParamList, T>;
