import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import {
  financeService,
  type FinanceDashboardDto,
} from '../../../services/api';
import { downloadAndSharePdf } from '../../../services/pdf/pdfExportService';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

type Nav = NativeStackNavigationProp<MainStackParamList>;

const MENU_ITEMS: {
  key: keyof MainStackParamList;
  icon: React.ComponentProps<typeof Ionicons>['name'];
  labelKey:
    | 'financeModule.chartOfAccounts'
    | 'financeModule.journals'
    | 'financeModule.newJournal'
    | 'financeModule.periods'
    | 'financeModule.cashAndBank'
    | 'financeModule.newBankTransaction'
    | 'financeModule.invoices'
    | 'financeModule.newInvoice'
    | 'financeModule.supplierBills'
    | 'financeModule.newBill'
    | 'financeModule.newPayment'
    | 'financeModule.paymentAllocation'
    | 'financeModule.autoPost'
    | 'financeModule.expenses'
    | 'financeModule.newExpense'
    | 'financeModule.budgets'
    | 'financeModule.newBudget'
    | 'financeModule.costCenters'
    | 'financeModule.reports';
  permission?: string;
}[] = [
  { key: 'ChartOfAccounts', icon: 'list-outline', labelKey: 'financeModule.chartOfAccounts', permission: 'accounts.read' },
  { key: 'JournalEntries', icon: 'book-outline', labelKey: 'financeModule.journals', permission: 'journals.read' },
  { key: 'JournalEntryForm', icon: 'add-circle-outline', labelKey: 'financeModule.newJournal', permission: 'journals.create' },
  { key: 'AccountingPeriods', icon: 'calendar-outline', labelKey: 'financeModule.periods', permission: 'periods.read' },
  { key: 'CashBankAccounts', icon: 'card-outline', labelKey: 'financeModule.cashAndBank', permission: 'accounts.read' },
  { key: 'BankTransactionForm', icon: 'add-circle-outline', labelKey: 'financeModule.newBankTransaction', permission: 'bank.reconcile' },
  { key: 'CustomerInvoices', icon: 'receipt-outline', labelKey: 'financeModule.invoices', permission: 'invoices.read' },
  { key: 'InvoiceForm', icon: 'add-circle-outline', labelKey: 'financeModule.newInvoice', permission: 'invoices.create' },
  { key: 'SupplierBills', icon: 'document-text-outline', labelKey: 'financeModule.supplierBills', permission: 'invoices.read' },
  { key: 'SupplierBillForm', icon: 'add-circle-outline', labelKey: 'financeModule.newBill', permission: 'invoices.create' },
  { key: 'PaymentForm', icon: 'swap-horizontal-outline', labelKey: 'financeModule.newPayment', permission: 'payments.create' },
  {
    key: 'PaymentAllocation',
    icon: 'git-merge-outline',
    labelKey: 'financeModule.paymentAllocation',
    permission: 'payments.allocate',
  },
  { key: 'ExpensesList', icon: 'trending-down-outline', labelKey: 'financeModule.expenses', permission: 'expenses.read' },
  { key: 'ExpenseForm', icon: 'add-circle-outline', labelKey: 'financeModule.newExpense', permission: 'expenses.create' },
  { key: 'BudgetsList', icon: 'pie-chart-outline', labelKey: 'financeModule.budgets', permission: 'budgets.read' },
  { key: 'BudgetForm', icon: 'add-circle-outline', labelKey: 'financeModule.newBudget', permission: 'budgets.manage' },
  { key: 'CostCenters', icon: 'layers-outline', labelKey: 'financeModule.costCenters', permission: 'accounts.read' },
];

const FinanceScreen = () => {
  const { t, language } = useTranslation();
  const navigation = useNavigation<Nav>();
  const hasPermission = useAppStore(state => state.hasPermission);
  const accessToken = useAppStore(state => state.accessToken);
  const canViewReports = hasPermission('reports.financial');
  const [exportingPdf, setExportingPdf] = useState<string | null>(null);
  const visibleMenuItems = MENU_ITEMS.filter(
    item => !item.permission || hasPermission(item.permission),
  );

  const handleExportPdf = useCallback(
    async (report: 'trial-balance' | 'statements') => {
      setExportingPdf(report);
      try {
        const lang: 'en' | 'ar' = language === 'ar' ? 'ar' : 'en';
        const url =
          report === 'trial-balance'
            ? financeService.getTrialBalancePdfUrl(lang)
            : financeService.getStatementsSummaryPdfUrl(lang);
        const filename =
          report === 'trial-balance'
            ? `trial-balance-${lang}.pdf`
            : `financial-statements-${lang}.pdf`;
        const title =
          report === 'trial-balance'
            ? t('financeModule.trialBalancePdf')
            : t('financeModule.statementsPdf');
        await downloadAndSharePdf({
          url,
          filename,
          title,
          accessToken,
        });
      } catch (e: unknown) {
        Alert.alert(
          t('financeModule.exportPdf'),
          e instanceof Error ? e.message : t('financeModule.exportPdfError'),
        );
      } finally {
        setExportingPdf(null);
      }
    },
    [accessToken, language, t],
  );
  const [data, setData] = useState<FinanceDashboardDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (isRefresh = false) => {
    try {
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      const res = await financeService.getDashboard();
      setData(res);
    } catch {
      setError(t('financeModule.loadError'));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const ccy = data?.base_currency_code ?? '';

  return (
    <ScreenContainer>
      <AppHeader
        title={t('financeModule.dashboardTitle')}
        subtitle={t('financeModule.dashboardSubtitle')}
        showBack={false}
      />
      <ScrollView
        contentContainerStyle={styles.content}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={() => load(true)}
            tintColor={theme.colors.primary}
          />
        }
      >
        {loading && !data ? (
          <ActivityIndicator color={theme.colors.primary} style={styles.loader} />
        ) : error && !data ? (
          <TouchableOpacity style={styles.errorBox} onPress={() => load()}>
            <Text style={styles.errorText}>{error}</Text>
          </TouchableOpacity>
        ) : data ? (
          <View style={styles.kpiGrid}>
            <KpiCard label={t('financeModule.cashPosition')} value={`${data.total_cash_position} ${ccy}`} />
            <KpiCard label={t('financeModule.bankBalance')} value={`${data.total_bank_balance} ${ccy}`} />
            <KpiCard label={t('financeModule.receivables')} value={`${data.total_receivables} ${ccy}`} />
            <KpiCard label={t('financeModule.payables')} value={`${data.total_payables} ${ccy}`} />
            <KpiCard label={t('financeModule.revenue')} value={`${data.total_invoiced_revenue} ${ccy}`} />
            <KpiCard label={t('financeModule.expenses')} value={`${data.total_expenses} ${ccy}`} />
            <KpiCard label={t('financeModule.netProfit')} value={`${data.net_profit} ${ccy}`} highlight />
          </View>
        ) : null}

        <View style={styles.menuList}>
          {visibleMenuItems.map((item) => (
            <TouchableOpacity
              key={item.key}
              testID={`finance-menu-${item.key}`}
              style={styles.menuRow}
              onPress={() => navigation.navigate(item.key as never)}
            >
              <Ionicons name={item.icon} size={22} color={theme.colors.primary} />
              <Text style={styles.menuLabel}>{t(item.labelKey)}</Text>
              <Ionicons name="chevron-forward-outline" size={18} color={theme.colors.textMuted} />
            </TouchableOpacity>
          ))}
        </View>

        {canViewReports ? (
          <View style={styles.menuList} testID="finance-reports-section">
            <Text style={styles.sectionTitle}>{t('financeModule.reportsSection')}</Text>
            <TouchableOpacity
              testID="finance-menu-FinanceReports"
              style={styles.menuRow}
              onPress={() => navigation.navigate('FinanceReports')}
            >
              <Ionicons name="stats-chart-outline" size={22} color={theme.colors.primary} />
              <Text style={styles.menuLabel}>{t('financeModule.reports')}</Text>
              <Ionicons name="chevron-forward-outline" size={18} color={theme.colors.textMuted} />
            </TouchableOpacity>
            <TouchableOpacity
              testID="finance-pdf-trial-balance"
              style={styles.menuRow}
              disabled={exportingPdf !== null}
              onPress={() => handleExportPdf('trial-balance')}
            >
              <Ionicons name="document-outline" size={22} color={theme.colors.primary} />
              <Text style={styles.menuLabel}>{t('financeModule.trialBalancePdf')}</Text>
              {exportingPdf === 'trial-balance' ? (
                <ActivityIndicator size="small" color={theme.colors.primary} />
              ) : (
                <Ionicons name="share-outline" size={18} color={theme.colors.textMuted} />
              )}
            </TouchableOpacity>
            <TouchableOpacity
              testID="finance-pdf-statements"
              style={styles.menuRow}
              disabled={exportingPdf !== null}
              onPress={() => handleExportPdf('statements')}
            >
              <Ionicons name="document-text-outline" size={22} color={theme.colors.primary} />
              <Text style={styles.menuLabel}>{t('financeModule.statementsPdf')}</Text>
              {exportingPdf === 'statements' ? (
                <ActivityIndicator size="small" color={theme.colors.primary} />
              ) : (
                <Ionicons name="share-outline" size={18} color={theme.colors.textMuted} />
              )}
            </TouchableOpacity>
          </View>
        ) : null}
      </ScrollView>
    </ScreenContainer>
  );
};

const KpiCard = ({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string;
  highlight?: boolean;
}) => (
  <View style={[styles.kpiCard, highlight && styles.kpiHighlight]}>
    <Text style={styles.kpiLabel}>{label}</Text>
    <Text style={[styles.kpiValue, highlight && styles.kpiValueHighlight]}>{value}</Text>
  </View>
);

const styles = StyleSheet.create({
  content: { padding: theme.spacing.md, gap: theme.spacing.md },
  loader: { marginVertical: theme.spacing.xl },
  errorBox: {
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  errorText: { color: theme.colors.textSecondary, textAlign: 'center' },
  kpiGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: theme.spacing.sm },
  kpiCard: {
    width: '48%',
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  kpiHighlight: { width: '100%', borderColor: theme.colors.primary },
  kpiLabel: { color: theme.colors.textMuted, fontSize: 12, marginBottom: 4 },
  kpiValue: { color: theme.colors.textPrimary, fontSize: 16, fontWeight: '700' },
  kpiValueHighlight: { color: theme.colors.primary },
  menuList: { gap: theme.spacing.xs },
  sectionTitle: {
    color: theme.colors.textSecondary,
    fontSize: 13,
    fontWeight: '700',
    marginTop: theme.spacing.xs,
    marginBottom: 2,
  },
  menuRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  menuLabel: { flex: 1, color: theme.colors.textPrimary, fontSize: 15, fontWeight: '600' },
});

export default FinanceScreen;
