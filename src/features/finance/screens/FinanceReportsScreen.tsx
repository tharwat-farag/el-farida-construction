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

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import {
  financeService,
  type AccountDto,
  type AgingBucketDto,
  type BudgetVsActualDto,
  type CashFlowStatementDto,
  type GeneralLedgerDto,
  type ProjectProfitabilityDto,
  type StatementSummaryDto,
  type TaxSummaryDto,
  type TrialBalanceDto,
} from '../../../services/api';
import { theme } from '../../../theme';
import { downloadAndSharePdf } from '../../../services/pdf/pdfExportService';
import { useAppStore } from '../../../store';
import SearchablePicker from '../components/SearchablePicker';

const FinanceReportsScreen = () => {
  const { t, isRTL, language } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);
  const accessToken = useAppStore(state => state.accessToken);
  const canExportPdf = hasPermission('reports.financial');
  const [exportingPdf, setExportingPdf] = useState<string | null>(null);
  const [tb, setTb] = useState<TrialBalanceDto | null>(null);
  const [stmt, setStmt] = useState<StatementSummaryDto | null>(null);
  const [ar, setAr] = useState<AgingBucketDto | null>(null);
  const [ap, setAp] = useState<AgingBucketDto | null>(null);
  const [cf, setCf] = useState<CashFlowStatementDto | null>(null);
  const [pp, setPp] = useState<ProjectProfitabilityDto | null>(null);
  const [bva, setBva] = useState<BudgetVsActualDto | null>(null);
  const [tax, setTax] = useState<TaxSummaryDto | null>(null);
  const [accounts, setAccounts] = useState<AccountDto[]>([]);
  const [selectedAccountId, setSelectedAccountId] = useState<string | null>(null);
  const [gl, setGl] = useState<GeneralLedgerDto | null>(null);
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
      const [tbRes, stmtRes, arRes, apRes, cfRes, ppRes, bvaRes, taxRes, acctRes] =
        await Promise.allSettled([
          financeService.getTrialBalance(),
          financeService.getStatementsSummary(),
          financeService.getReceivablesAging(),
          financeService.getPayablesAging(),
          financeService.getCashFlowStatement(),
          financeService.getProjectProfitability(),
          financeService.getBudgetVsActual(),
          financeService.getTaxSummary(),
          financeService.listAccounts(),
        ]);
      if (tbRes.status === 'fulfilled') setTb(tbRes.value);
      if (stmtRes.status === 'fulfilled') setStmt(stmtRes.value);
      if (arRes.status === 'fulfilled') setAr(arRes.value);
      if (apRes.status === 'fulfilled') setAp(apRes.value);
      if (cfRes.status === 'fulfilled') setCf(cfRes.value);
      if (ppRes.status === 'fulfilled') setPp(ppRes.value);
      if (bvaRes.status === 'fulfilled') setBva(bvaRes.value);
      if (taxRes.status === 'fulfilled') setTax(taxRes.value);
      if (acctRes.status === 'fulfilled') {
        setAccounts(acctRes.value.filter(a => a.allow_journal_entries));
      }
      const firstErr = [tbRes, stmtRes, arRes, apRes, cfRes, ppRes, bvaRes, taxRes, acctRes].find(
        r => r.status === 'rejected',
      );
      if (firstErr && firstErr.status === 'rejected') {
        setError(firstErr.reason instanceof Error ? firstErr.reason.message : t('financeModule.loadError'));
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSelectAccount = async (id: string) => {
    setSelectedAccountId(id);
    try {
      setError(null);
      const res = await financeService.getGeneralLedger(id);
      setGl(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : t('financeModule.loadError'));
    }
  };

  const handleExportPdf = async (report: 'trial-balance' | 'statements') => {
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
  };

  const ccy = stmt?.base_currency_code ?? tb?.base_currency_code ?? '';

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.reports')} />
      {loading ? (
        <ActivityIndicator color={theme.colors.primary} style={styles.loader} />
      ) : (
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
          {error ? (
            <View style={styles.card}>
              <Text style={styles.meta}>{error}</Text>
            </View>
          ) : null}
          {tb && (
            <View style={styles.card}>
              <Text style={styles.title}>
                {t('financeModule.trialBalance')} ({tb.is_balanced ? t('financeModule.balanced') : t('financeModule.unbalanced')})
              </Text>
              <Text style={styles.meta}>DR: {tb.total_debit} {ccy} · CR: {tb.total_credit} {ccy}</Text>
              {canExportPdf ? (
                <TouchableOpacity
                  testID="reports-pdf-trial-balance"
                  style={styles.pdfBtn}
                  disabled={exportingPdf !== null}
                  onPress={() => handleExportPdf('trial-balance')}
                >
                  <Text style={styles.pdfBtnText}>{t('financeModule.trialBalancePdf')}</Text>
                </TouchableOpacity>
              ) : null}
            </View>
          )}
          {stmt && (
            <>
              <View style={styles.card}>
                <Text style={styles.title}>{t('financeModule.incomeStatement')}</Text>
                <Text style={styles.rowText}>{t('financeModule.revenue')}: {stmt.total_revenue} {ccy}</Text>
                <Text style={styles.rowText}>{t('financeModule.expenses')}: {stmt.total_expenses} {ccy}</Text>
                <Text style={styles.highlight}>{t('financeModule.netProfit')}: {stmt.net_income} {ccy}</Text>
                {canExportPdf ? (
                  <TouchableOpacity
                    testID="reports-pdf-statements"
                    style={styles.pdfBtn}
                    disabled={exportingPdf !== null}
                    onPress={() => handleExportPdf('statements')}
                  >
                    <Text style={styles.pdfBtnText}>{t('financeModule.statementsPdf')}</Text>
                  </TouchableOpacity>
                ) : null}
              </View>
              <View style={styles.card}>
                <Text style={styles.title}>
                  {t('financeModule.balanceSheet')} ({stmt.is_balance_sheet_balanced ? t('financeModule.balanced') : t('financeModule.unbalanced')})
                </Text>
                <Text style={styles.rowText}>Assets: {stmt.total_assets} {ccy}</Text>
                <Text style={styles.rowText}>Liabilities: {stmt.total_liabilities} {ccy}</Text>
                <Text style={styles.rowText}>Equity: {stmt.total_equity} {ccy}</Text>
              </View>
            </>
          )}
          {cf && (
            <View style={styles.card}>
              <Text style={styles.title}>{t('financeModule.cashFlow')}</Text>
              <Text style={styles.rowText}>Opening: {cf.opening_cash_balance} {ccy}</Text>
              <Text style={styles.rowText}>Inflows: {cf.cash_inflows} · Outflows: {cf.cash_outflows}</Text>
              <Text style={styles.highlight}>Closing: {cf.closing_cash_balance} {ccy}</Text>
            </View>
          )}
          {tax && (
            <View style={styles.card}>
              <Text style={styles.title}>{t('financeModule.taxSummary')}</Text>
              <Text style={styles.rowText}>Output Tax: {tax.total_output_tax} {ccy}</Text>
              <Text style={styles.rowText}>Input Tax: {tax.total_input_tax} {ccy}</Text>
              <Text style={styles.highlight}>Net Tax: {tax.net_tax_position} {ccy}</Text>
            </View>
          )}
          {ar && (
            <View style={styles.card}>
              <Text style={styles.title}>{t('financeModule.receivables')} — {t('financeModule.aging')}</Text>
              <Text style={styles.rowText}>0–30: {ar.bucket_0_30} | 31–60: {ar.bucket_31_60}</Text>
              <Text style={styles.rowText}>61–90: {ar.bucket_61_90} | 90+: {ar.bucket_90_plus}</Text>
              <Text style={styles.highlight}>Total: {ar.total_outstanding} {ccy}</Text>
            </View>
          )}
          {ap && (
            <View style={styles.card}>
              <Text style={styles.title}>{t('financeModule.payables')} — {t('financeModule.aging')}</Text>
              <Text style={styles.rowText}>0–30: {ap.bucket_0_30} | 31–60: {ap.bucket_31_60}</Text>
              <Text style={styles.rowText}>61–90: {ap.bucket_61_90} | 90+: {ap.bucket_90_plus}</Text>
              <Text style={styles.highlight}>Total: {ap.total_outstanding} {ccy}</Text>
            </View>
          )}
          {pp && pp.projects.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.title}>{t('financeModule.projectProfitability')}</Text>
              {pp.projects.map(p => (
                <Text key={p.project_id} style={styles.rowText}>
                  {p.project_code}: Rev {p.invoiced_revenue} · Cost {p.actual_cost} · GP {p.gross_profit} {ccy}
                </Text>
              ))}
            </View>
          )}
          {bva && bva.rows.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.title}>{t('financeModule.budgetVsActual')}</Text>
              {bva.rows.map(r => (
                <Text key={r.budget_id} style={styles.rowText}>
                  {r.budget_number}: Plan {r.planned_amount} · Actual {r.actual_spent} ({r.utilization_percent}%)
                </Text>
              ))}
            </View>
          )}
          <View style={styles.card}>
            <Text style={styles.title}>{t('financeModule.generalLedger')}</Text>
            <SearchablePicker
              label="Account"
              placeholder="Select account"
              options={accounts.map(a => ({
                id: a.id,
                label: `${a.code} — ${(isRTL && a.name_ar) || a.name_en}`,
                subtitle: a.category,
              }))}
              selectedId={selectedAccountId}
              onSelect={o => handleSelectAccount(o.id)}
            />
            {gl && (
              <View style={styles.glBox}>
                <Text style={styles.rowText}>Opening: {gl.opening_balance} · Closing: {gl.closing_balance} {ccy}</Text>
                {gl.lines.map(ln => (
                  <Text key={`${ln.journal_id}-${ln.debit}-${ln.credit}`} style={styles.meta}>
                    {ln.journal_date} {ln.journal_number}: DR {ln.debit} / CR {ln.credit} → {ln.running_balance}
                  </Text>
                ))}
              </View>
            )}
          </View>
        </ScrollView>
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  loader: { marginTop: theme.spacing.xl },
  content: { padding: theme.spacing.md, gap: theme.spacing.sm },
  card: {
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
    gap: 6,
  },
  title: { color: theme.colors.primary, fontSize: 15, fontWeight: '700' },
  meta: { color: theme.colors.textMuted, fontSize: 12 },
  rowText: { color: theme.colors.textSecondary, fontSize: 13 },
  highlight: { color: theme.colors.textPrimary, fontSize: 14, fontWeight: '700', marginTop: 2 },
  glBox: { gap: 4, marginTop: theme.spacing.xs },
  pdfBtn: {
    marginTop: 6,
    borderWidth: 1,
    borderColor: theme.colors.primary,
    borderRadius: theme.radius.sm,
    paddingVertical: 6,
    paddingHorizontal: theme.spacing.sm,
    alignSelf: 'flex-start',
  },
  pdfBtnText: { color: theme.colors.primary, fontSize: 12, fontWeight: '700' },
});

export default FinanceReportsScreen;
