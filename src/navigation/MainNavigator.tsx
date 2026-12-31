import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';

import CustomerDetailsScreen from '../features/customers/screens/CustomerDetailsScreen';
import CustomerFormScreen from '../features/customers/screens/CustomerFormScreen';
import ConvertReservationToSaleScreen from '../features/development/screens/ConvertReservationToSaleScreen';
import HandoversScreen from '../features/development/screens/HandoversScreen';
import PropertySalesScreen from '../features/development/screens/PropertySalesScreen';
import ReservationsScreen from '../features/development/screens/ReservationsScreen';
import UnitAvailabilityScreen from '../features/development/screens/UnitAvailabilityScreen';
import UnitsScreen from '../features/development/screens/UnitsScreen';
import BOQTemplatesScreen from '../features/estimations/screens/BOQTemplatesScreen';
import EstimateDetailsScreen from '../features/estimations/screens/EstimateDetailsScreen';
import EstimateFormScreen from '../features/estimations/screens/EstimateFormScreen';
import EstimatesScreen from '../features/estimations/screens/EstimatesScreen';
import DailyReportsScreen from '../features/execution/screens/DailyReportsScreen';
import EquipmentScreen from '../features/execution/screens/EquipmentScreen';
import HSERecordsScreen from '../features/execution/screens/HSERecordsScreen';
import InspectionsScreen from '../features/execution/screens/InspectionsScreen';
import MilestonesScreen from '../features/execution/screens/MilestonesScreen';
import SitesScreen from '../features/execution/screens/SitesScreen';
import TasksScreen from '../features/execution/screens/TasksScreen';
import WorkforceScreen from '../features/execution/screens/WorkforceScreen';
import InventoryDetailsScreen from '../features/materials/screens/InventoryDetailsScreen';
import InventoryOverviewScreen from '../features/materials/screens/InventoryOverviewScreen';
import MaterialDetailsScreen from '../features/materials/screens/MaterialDetailsScreen';
import MaterialFormScreen from '../features/materials/screens/MaterialFormScreen';
import MaterialsScreen from '../features/materials/screens/MaterialsScreen';
import StockMovementFormScreen from '../features/materials/screens/StockMovementFormScreen';
import StockMovementsScreen from '../features/materials/screens/StockMovementsScreen';
import SupplierDetailsScreen from '../features/materials/screens/SupplierDetailsScreen';
import SupplierFormScreen from '../features/materials/screens/SupplierFormScreen';
import SupplierPricesScreen from '../features/materials/screens/SupplierPricesScreen';
import SuppliersScreen from '../features/materials/screens/SuppliersScreen';
import WarehouseDetailsScreen from '../features/materials/screens/WarehouseDetailsScreen';
import WarehousesScreen from '../features/materials/screens/WarehousesScreen';
import ConvertMRToPOScreen from '../features/procurement/screens/ConvertMRToPOScreen';
import GoodsReceiptsScreen from '../features/procurement/screens/GoodsReceiptsScreen';
import MaterialRequestDetailsScreen from '../features/procurement/screens/MaterialRequestDetailsScreen';
import MaterialRequestFormScreen from '../features/procurement/screens/MaterialRequestFormScreen';
import MaterialRequestsScreen from '../features/procurement/screens/MaterialRequestsScreen';
import ProjectMaterialCostSummaryScreen from '../features/procurement/screens/ProjectMaterialCostSummaryScreen';
import PurchaseOrderDetailsScreen from '../features/procurement/screens/PurchaseOrderDetailsScreen';
import PurchaseOrdersScreen from '../features/procurement/screens/PurchaseOrdersScreen';
import ReceivePOScreen from '../features/procurement/screens/ReceivePOScreen';
import ProjectDetailsScreen from '../features/projects/screens/ProjectDetailsScreen';
import ContractAmendmentsScreen from '../features/quotations/screens/ContractAmendmentsScreen';
import ContractApprovalScreen from '../features/quotations/screens/ContractApprovalScreen';
import ContractDetailsScreen from '../features/quotations/screens/ContractDetailsScreen';
import ContractFormScreen from '../features/quotations/screens/ContractFormScreen';
import ContractPaymentScheduleScreen from '../features/quotations/screens/ContractPaymentScheduleScreen';
import ContractsScreen from '../features/quotations/screens/ContractsScreen';
import QuotationApprovalScreen from '../features/quotations/screens/QuotationApprovalScreen';
import QuotationDetailsScreen from '../features/quotations/screens/QuotationDetailsScreen';
import QuotationFormScreen from '../features/quotations/screens/QuotationFormScreen';
import QuotationItemsScreen from '../features/quotations/screens/QuotationItemsScreen';
import QuotationPreviewScreen from '../features/quotations/screens/QuotationPreviewScreen';
import QuotationRevisionsScreen from '../features/quotations/screens/QuotationRevisionsScreen';
import QuotationsScreen from '../features/quotations/screens/QuotationsScreen';
import ProjectFormScreen from '../features/projects/screens/ProjectFormScreen';
import ProjectMembersScreen from '../features/projects/screens/ProjectMembersScreen';
import AccountProfileScreen from '../features/settings/screens/AccountProfileScreen';
import CompanyMembersScreen from '../features/settings/screens/CompanyMembersScreen';
import CompanyProfileScreen from '../features/settings/screens/CompanyProfileScreen';
import CompanySelectionScreen from '../features/settings/screens/CompanySelectionScreen';
import CreateCompanyScreen from '../features/settings/screens/CreateCompanyScreen';
import DiagnosticsScreen from '../features/settings/screens/DiagnosticsScreen';
import InviteMemberScreen from '../features/settings/screens/InviteMemberScreen';
import AccountingPeriodsScreen from '../features/finance/screens/AccountingPeriodsScreen';
import BankTransactionFormScreen from '../features/finance/screens/BankTransactionFormScreen';
import BudgetFormScreen from '../features/finance/screens/BudgetFormScreen';
import BudgetsListScreen from '../features/finance/screens/BudgetsListScreen';
import CashBankAccountsScreen from '../features/finance/screens/CashBankAccountsScreen';
import ChartOfAccountsScreen from '../features/finance/screens/ChartOfAccountsScreen';
import CostCentersScreen from '../features/finance/screens/CostCentersScreen';
import CustomerInvoicesScreen from '../features/finance/screens/CustomerInvoicesScreen';
import ExpenseFormScreen from '../features/finance/screens/ExpenseFormScreen';
import ExpensesListScreen from '../features/finance/screens/ExpensesListScreen';
import FinanceReportsScreen from '../features/finance/screens/FinanceReportsScreen';
import InvoiceFormScreen from '../features/finance/screens/InvoiceFormScreen';
import JournalEntriesScreen from '../features/finance/screens/JournalEntriesScreen';
import JournalEntryFormScreen from '../features/finance/screens/JournalEntryFormScreen';
import PaymentAllocationScreen from '../features/finance/screens/PaymentAllocationScreen';
import PaymentFormScreen from '../features/finance/screens/PaymentFormScreen';
import ReservationFormScreen from '../features/development/screens/ReservationFormScreen';
import SupplierBillFormScreen from '../features/finance/screens/SupplierBillFormScreen';
import SupplierBillsScreen from '../features/finance/screens/SupplierBillsScreen';
import UnitFormScreen from '../features/development/screens/UnitFormScreen';
import RoleAssignmentScreen from '../features/settings/screens/RoleAssignmentScreen';
import { theme } from '../theme';
import MainTabNavigator from './MainTabNavigator';
import type { MainStackParamList } from './types';

const Stack = createNativeStackNavigator<MainStackParamList>();

const MainNavigator = () => {
  return (
    <Stack.Navigator
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Screen name="Tabs" component={MainTabNavigator} />
      <Stack.Screen
        name="CompanySelection"
        component={CompanySelectionScreen}
      />
      <Stack.Screen name="CreateCompany" component={CreateCompanyScreen} />
      <Stack.Screen name="CompanyProfile" component={CompanyProfileScreen} />
      <Stack.Screen name="CompanyMembers" component={CompanyMembersScreen} />
      <Stack.Screen name="InviteMember" component={InviteMemberScreen} />
      <Stack.Screen name="RoleAssignment" component={RoleAssignmentScreen} />
      <Stack.Screen name="AccountProfile" component={AccountProfileScreen} />
      <Stack.Screen name="CustomerDetails" component={CustomerDetailsScreen} />
      <Stack.Screen name="CustomerForm" component={CustomerFormScreen} />
      <Stack.Screen name="ProjectDetails" component={ProjectDetailsScreen} />
      <Stack.Screen name="ProjectForm" component={ProjectFormScreen} />
      <Stack.Screen name="ProjectMembers" component={ProjectMembersScreen} />
      <Stack.Screen name="Estimates" component={EstimatesScreen} />
      <Stack.Screen name="EstimateDetails" component={EstimateDetailsScreen} />
      <Stack.Screen name="EstimateForm" component={EstimateFormScreen} />
      <Stack.Screen name="BOQTemplates" component={BOQTemplatesScreen} />
      <Stack.Screen name="Materials" component={MaterialsScreen} />
      <Stack.Screen name="MaterialDetails" component={MaterialDetailsScreen} />
      <Stack.Screen name="MaterialForm" component={MaterialFormScreen} />
      <Stack.Screen name="Suppliers" component={SuppliersScreen} />
      <Stack.Screen name="SupplierDetails" component={SupplierDetailsScreen} />
      <Stack.Screen name="SupplierForm" component={SupplierFormScreen} />
      <Stack.Screen name="SupplierPrices" component={SupplierPricesScreen} />
      <Stack.Screen name="Warehouses" component={WarehousesScreen} />
      <Stack.Screen name="WarehouseDetails" component={WarehouseDetailsScreen} />
      <Stack.Screen name="InventoryOverview" component={InventoryOverviewScreen} />
      <Stack.Screen name="InventoryDetails" component={InventoryDetailsScreen} />
      <Stack.Screen name="StockMovements" component={StockMovementsScreen} />
      <Stack.Screen name="StockMovementForm" component={StockMovementFormScreen} />
      <Stack.Screen name="Quotations" component={QuotationsScreen} />
      <Stack.Screen name="QuotationDetails" component={QuotationDetailsScreen} />
      <Stack.Screen name="QuotationForm" component={QuotationFormScreen} />
      <Stack.Screen name="QuotationItems" component={QuotationItemsScreen} />
      <Stack.Screen name="QuotationApproval" component={QuotationApprovalScreen} />
      <Stack.Screen name="QuotationRevisions" component={QuotationRevisionsScreen} />
      <Stack.Screen name="QuotationPreview" component={QuotationPreviewScreen} />
      <Stack.Screen name="Contracts" component={ContractsScreen} />
      <Stack.Screen name="ContractDetails" component={ContractDetailsScreen} />
      <Stack.Screen name="ContractForm" component={ContractFormScreen} />
      <Stack.Screen name="ContractApproval" component={ContractApprovalScreen} />
      <Stack.Screen name="ContractAmendments" component={ContractAmendmentsScreen} />
      <Stack.Screen name="ContractPaymentSchedule" component={ContractPaymentScheduleScreen} />
      <Stack.Screen name="Sites" component={SitesScreen} />
      <Stack.Screen name="Tasks" component={TasksScreen} />
      <Stack.Screen name="DailyReports" component={DailyReportsScreen} />
      <Stack.Screen name="Workforce" component={WorkforceScreen} />
      <Stack.Screen name="Equipment" component={EquipmentScreen} />
      <Stack.Screen name="Inspections" component={InspectionsScreen} />
      <Stack.Screen name="HSERecords" component={HSERecordsScreen} />
      <Stack.Screen name="Milestones" component={MilestonesScreen} />
      <Stack.Screen name="Units" component={UnitsScreen} />
      <Stack.Screen name="Reservations" component={ReservationsScreen} />
      <Stack.Screen name="PropertySales" component={PropertySalesScreen} />
      <Stack.Screen name="Handovers" component={HandoversScreen} />
      <Stack.Screen name="UnitAvailability" component={UnitAvailabilityScreen} />
      <Stack.Screen name="ChartOfAccounts" component={ChartOfAccountsScreen} />
      <Stack.Screen name="JournalEntries" component={JournalEntriesScreen} />
      <Stack.Screen name="AccountingPeriods" component={AccountingPeriodsScreen} />
      <Stack.Screen name="CashBankAccounts" component={CashBankAccountsScreen} />
      <Stack.Screen name="CustomerInvoices" component={CustomerInvoicesScreen} />
      <Stack.Screen name="SupplierBills" component={SupplierBillsScreen} />
      <Stack.Screen name="ExpensesList" component={ExpensesListScreen} />
      <Stack.Screen name="BudgetsList" component={BudgetsListScreen} />
      <Stack.Screen name="FinanceReports" component={FinanceReportsScreen} />
      <Stack.Screen name="JournalEntryForm" component={JournalEntryFormScreen} />
      <Stack.Screen name="InvoiceForm" component={InvoiceFormScreen} />
      <Stack.Screen name="SupplierBillForm" component={SupplierBillFormScreen} />
      <Stack.Screen name="PaymentForm" component={PaymentFormScreen} />
      <Stack.Screen name="ExpenseForm" component={ExpenseFormScreen} />
      <Stack.Screen name="BudgetForm" component={BudgetFormScreen} />
      <Stack.Screen name="CostCenters" component={CostCentersScreen} />
      <Stack.Screen name="UnitForm" component={UnitFormScreen} />
      <Stack.Screen name="ReservationForm" component={ReservationFormScreen} />
      <Stack.Screen
        name="ConvertReservationToSale"
        component={ConvertReservationToSaleScreen}
      />
      <Stack.Screen name="PaymentAllocation" component={PaymentAllocationScreen} />
      <Stack.Screen name="BankTransactionForm" component={BankTransactionFormScreen} />
      <Stack.Screen name="MaterialRequests" component={MaterialRequestsScreen} />
      <Stack.Screen name="MaterialRequestDetails" component={MaterialRequestDetailsScreen} />
      <Stack.Screen name="MaterialRequestForm" component={MaterialRequestFormScreen} />
      <Stack.Screen name="ConvertMRToPO" component={ConvertMRToPOScreen} />
      <Stack.Screen
        name="ProjectMaterialCostSummary"
        component={ProjectMaterialCostSummaryScreen}
      />
      <Stack.Screen name="PurchaseOrders" component={PurchaseOrdersScreen} />
      <Stack.Screen name="PurchaseOrderDetails" component={PurchaseOrderDetailsScreen} />
      <Stack.Screen name="ReceivePO" component={ReceivePOScreen} />
      <Stack.Screen name="GoodsReceipts" component={GoodsReceiptsScreen} />
      <Stack.Screen name="Diagnostics" component={DiagnosticsScreen} />
    </Stack.Navigator>
  );
};

export default MainNavigator;
