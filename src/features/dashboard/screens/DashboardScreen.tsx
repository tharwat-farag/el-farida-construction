import React, { useCallback, useState } from 'react';
import { RefreshControl, ScrollView, StyleSheet, TouchableOpacity, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppText,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import {
  customersService,
  financeService,
  isBackendConfigured,
  procurementService,
  projectsService,
  type FinanceDashboardDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

type Nav = NativeStackNavigationProp<MainStackParamList>;

interface DashboardMetrics {
  projectsCount: number | null;
  customersCount: number | null;
  materialRequestsCount: number | null;
  finance: FinanceDashboardDto | null;
}

const formatAmount = (value?: string | number | null): string => {
  const num = Number(value ?? 0);
  if (!Number.isFinite(num)) {
    return '0.00';
  }
  return num.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
};

const DashboardScreen = () => {
  const { t, language } = useTranslation();
  const navigation = useNavigation<Nav>();
  const currency = useAppStore(state => state.currency);
  const memberships = useAppStore(state => state.memberships);
  const activeCompanyId = useAppStore(state => state.activeCompanyId);
  const hasPermission = useAppStore(state => state.hasPermission);
  const backendReady = isBackendConfigured();

  const [metrics, setMetrics] = useState<DashboardMetrics>({
    projectsCount: null,
    customersCount: null,
    materialRequestsCount: null,
    finance: null,
  });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeMembership = memberships.find(
    m => m.company_id === activeCompanyId,
  );
  const companyLabel = activeMembership
    ? language === 'ar' && activeMembership.company_name_ar
      ? activeMembership.company_name_ar
      : activeMembership.company_name_en
    : t('brand.fullName');

  const loadMetrics = useCallback(
    async (isRefresh = false) => {
      if (!backendReady || !activeCompanyId) {
        setLoading(false);
        return;
      }
      try {
        if (isRefresh) {
          setRefreshing(true);
        } else {
          setLoading(true);
        }
        setError(null);

        const [projectsRes, customersRes, mrRes, financeRes] =
          await Promise.allSettled([
            projectsService.list({ page: 1, page_size: 1 }),
            customersService.list({ page: 1, page_size: 1 }),
            procurementService.listMaterialRequests({ page: 1, page_size: 1 }),
            financeService.getDashboard(),
          ]);

        const allFailed =
          projectsRes.status === 'rejected' &&
          customersRes.status === 'rejected' &&
          mrRes.status === 'rejected' &&
          financeRes.status === 'rejected';

        if (allFailed) {
          setError(t('dashboard.loadError'));
          return;
        }

        setMetrics({
          projectsCount:
            projectsRes.status === 'fulfilled' ? projectsRes.value.total : null,
          customersCount:
            customersRes.status === 'fulfilled' ? customersRes.value.total : null,
          materialRequestsCount:
            mrRes.status === 'fulfilled' ? mrRes.value.total : null,
          finance:
            financeRes.status === 'fulfilled' ? financeRes.value : null,
        });
      } catch {
        setError(t('dashboard.loadError'));
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [activeCompanyId, backendReady, t],
  );

  useFocusEffect(
    useCallback(() => {
      loadMetrics();
    }, [loadMetrics]),
  );

  const allQuickActions: Array<{
    key: string;
    icon: React.ComponentProps<typeof Ionicons>['name'];
    label: string;
    onPress: () => void;
    visible?: boolean;
  }> = [
    {
      key: 'projects',
      icon: 'business-outline',
      label: t('dashboard.openProjects'),
      onPress: () => navigation.navigate('Tabs', { screen: 'Projects' }),
    },
    {
      key: 'finance',
      icon: 'wallet-outline',
      label: t('dashboard.openFinance'),
      onPress: () => navigation.navigate('Tabs', { screen: 'Finance' }),
    },
    {
      key: 'material-requests',
      icon: 'clipboard-outline',
      label: t('dashboard.openMaterialRequests'),
      onPress: () => navigation.navigate('MaterialRequests'),
      visible: hasPermission('material_requests.read'),
    },
    {
      key: 'purchase-orders',
      icon: 'cart-outline',
      label: t('dashboard.openPurchaseOrders'),
      onPress: () => navigation.navigate('PurchaseOrders'),
      visible: hasPermission('inventory.read'),
    },
    {
      key: 'quotations',
      icon: 'document-text-outline',
      label: t('dashboard.openQuotations'),
      onPress: () => navigation.navigate('Quotations'),
    },
    {
      key: 'execution',
      icon: 'construct-outline',
      label: t('dashboard.openExecution'),
      onPress: () => navigation.navigate('Sites'),
    },
    {
      key: 'real-estate',
      icon: 'home-outline',
      label: t('dashboard.openRealEstate'),
      onPress: () => navigation.navigate('Units'),
    },
    {
      key: 'inventory',
      icon: 'cube-outline',
      label: t('dashboard.openInventory'),
      onPress: () => navigation.navigate('InventoryOverview'),
    },
  ];
  const quickActions = allQuickActions.filter(item => item.visible !== false);

  const ccy = metrics.finance?.base_currency_code ?? currency;
  const cashAndBank =
    metrics.finance
      ? Number(metrics.finance.total_cash_position ?? 0) +
        Number(metrics.finance.total_bank_balance ?? 0)
      : null;

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader
        title={t('dashboard.title')}
        subtitle={companyLabel}
        showBack={false}
      />
      <ScrollView
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={() => loadMetrics(true)}
            tintColor={theme.colors.primary}
          />
        }
      >

      <AppText
        variant="label"
        color="textSecondary"
        autoAlign
        style={styles.sectionTitle}
      >
        {t('dashboard.kpisTitle')}
      </AppText>

      {loading ? (
        <LoadingIndicator />
      ) : error ? (
        <AppCard style={styles.errorCard}>
          <AppText variant="body" color="error" autoAlign>
            {error}
          </AppText>
          <AppButton
            label={t('common.retry')}
            size="sm"
            variant="secondary"
            onPress={() => loadMetrics()}
          />
        </AppCard>
      ) : (
        <View style={styles.kpiGrid}>
          <AppCard style={styles.kpiCard}>
            <AppText variant="caption" color="textMuted" autoAlign>
              {t('dashboard.kpiProjects')}
            </AppText>
            <AppText variant="h2" color="primary" autoAlign>
              {metrics.projectsCount ?? '—'}
            </AppText>
          </AppCard>
          <AppCard style={styles.kpiCard}>
            <AppText variant="caption" color="textMuted" autoAlign>
              {t('dashboard.kpiCustomers')}
            </AppText>
            <AppText variant="h2" color="textPrimary" autoAlign>
              {metrics.customersCount ?? '—'}
            </AppText>
          </AppCard>
          {metrics.materialRequestsCount !== null ? (
            <AppCard style={styles.kpiCard}>
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('dashboard.kpiMaterialRequests')}
              </AppText>
              <AppText variant="h2" color="textPrimary" autoAlign>
                {metrics.materialRequestsCount}
              </AppText>
            </AppCard>
          ) : null}
          {cashAndBank !== null ? (
            <AppCard style={styles.kpiCard}>
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('dashboard.kpiCashAndBank')}
              </AppText>
              <AppText variant="title" color="success" autoAlign>
                {ccy} {formatAmount(cashAndBank)}
              </AppText>
            </AppCard>
          ) : null}
          {metrics.finance ? (
            <>
              <AppCard style={styles.kpiCard}>
                <AppText variant="caption" color="textMuted" autoAlign>
                  {t('dashboard.kpiReceivables')}
                </AppText>
                <AppText variant="title" color="textPrimary" autoAlign>
                  {ccy} {formatAmount(metrics.finance.total_receivables)}
                </AppText>
              </AppCard>
              <AppCard style={styles.kpiCard}>
                <AppText variant="caption" color="textMuted" autoAlign>
                  {t('dashboard.kpiPayables')}
                </AppText>
                <AppText variant="title" color="warning" autoAlign>
                  {ccy} {formatAmount(metrics.finance.total_payables)}
                </AppText>
              </AppCard>
            </>
          ) : null}
        </View>
      )}

      <AppText
        variant="label"
        color="textSecondary"
        autoAlign
        style={[styles.sectionTitle, styles.sectionGap]}
      >
        {t('dashboard.quickAccessTitle')}
      </AppText>

      <View style={styles.actionGrid}>
        {quickActions.map(action => (
          <TouchableOpacity
            key={action.key}
            style={styles.actionTile}
            onPress={action.onPress}
            activeOpacity={0.78}
          >
            <View style={styles.actionIcon}>
              <Ionicons
                name={action.icon}
                size={22}
                color={theme.colors.primary}
              />
            </View>
            <AppText variant="caption" color="textPrimary" autoAlign>
              {action.label}
            </AppText>
          </TouchableOpacity>
        ))}
      </View>

      <AppText
        variant="label"
        color="textSecondary"
        autoAlign
        style={[styles.sectionTitle, styles.sectionGap]}
      >
        {t('dashboard.systemStatusTitle')}
      </AppText>

      <AppCard style={styles.statusCard}>
        <View style={styles.statusRow}>
          <AppText variant="label" color="textMuted">
            {t('dashboard.languageLabel')}
          </AppText>
          <AppText variant="label" color="textPrimary">
            {language === 'ar' ? t('settings.arabic') : t('settings.english')}
          </AppText>
        </View>
        <View style={styles.divider} />
        <View style={styles.statusRow}>
          <AppText variant="label" color="textMuted">
            {t('dashboard.currencyLabel')}
          </AppText>
          <AppText variant="label" color="primary">
            {ccy}
          </AppText>
        </View>
        <View style={styles.divider} />
        <View style={styles.statusRow}>
          <AppText variant="label" color="textMuted">
            {t('dashboard.backendLabel')}
          </AppText>
          <AppText
            variant="caption"
            color={backendReady ? 'success' : 'textSecondary'}
          >
            {backendReady
              ? t('dashboard.backendConnected')
              : t('dashboard.backendPlaceholder')}
          </AppText>
        </View>
      </AppCard>
      </ScrollView>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  sectionTitle: {
    marginBottom: theme.spacing.sm,
  },
  sectionGap: {
    marginTop: theme.spacing.xl,
  },
  errorCard: {
    gap: theme.spacing.sm,
  },
  kpiGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
  },
  kpiCard: {
    width: '48.5%',
    gap: theme.spacing.xxs,
  },
  actionGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
  },
  actionTile: {
    width: '48.5%',
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.lg,
    padding: theme.spacing.md,
    gap: theme.spacing.sm,
  },
  actionIcon: {
    width: 38,
    height: 38,
    borderRadius: theme.radius.md,
    backgroundColor: theme.colors.primarySurface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  statusCard: {
    gap: theme.spacing.md,
  },
  statusRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: theme.spacing.md,
  },
  divider: {
    height: 1,
    backgroundColor: theme.colors.border,
  },
});

export default DashboardScreen;
