import React, { useCallback, useRef, useState } from 'react';
import { Alert, Linking, StyleSheet, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppText,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import {
  ApiError,
  customersService,
  type CustomerActivityDto,
  type CustomerDto,
  type CustomerProjectDto,
  type CustomerSummaryDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const CustomerDetailsScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'CustomerDetails'>) => {
  const { customerId } = route.params;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const canUpdate = hasPermission('customers.update');
  const canDelete = hasPermission('customers.delete');

  const [customer, setCustomer] = useState<CustomerDto | null>(null);
  const [summary, setSummary] = useState<CustomerSummaryDto | null>(null);
  const [projects, setProjects] = useState<CustomerProjectDto[]>([]);
  const [activity, setActivity] = useState<CustomerActivityDto[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isArchiving, setIsArchiving] = useState(false);
  const [isRestoring, setIsRestoring] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isArchivingRef = useRef(false);
  const isRestoringRef = useRef(false);

  const navigateBackToCustomers = useCallback(() => {
    if (navigation.canGoBack()) {
      navigation.goBack();
    } else {
      navigation.navigate('Tabs', { screen: 'Customers' });
    }
  }, [navigation]);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [detail, sum, prj, act] = await Promise.all([
        customersService.getById(customerId),
        customersService.getSummary(customerId),
        customersService.getProjects(customerId),
        customersService.getActivity(customerId),
      ]);
      setCustomer(detail);
      setSummary(sum);
      setProjects(prj);
      setActivity(act);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [customerId, t]);

  useFocusEffect(
    useCallback(() => {
      loadData();
    }, [loadData]),
  );

  const handleCall = async () => {
    if (!customer?.phone) {
      return;
    }
    const url = `tel:${customer.phone}`;
    if (await Linking.canOpenURL(url)) {
      await Linking.openURL(url);
    }
  };

  const handleEmail = async () => {
    if (!customer?.email) {
      return;
    }
    const url = `mailto:${customer.email}`;
    if (await Linking.canOpenURL(url)) {
      await Linking.openURL(url);
    }
  };

  const handleArchive = () => {
    if (isArchivingRef.current || isArchiving) {
      return;
    }
    Alert.alert(
      t('customers.archiveConfirmTitle'),
      t('customers.archiveConfirmBody'),
      [
        { text: t('common.cancel'), style: 'cancel' },
        {
          text: t('customers.archiveAction'),
          style: 'destructive',
          onPress: async () => {
            if (isArchivingRef.current) {
              return;
            }
            isArchivingRef.current = true;
            setIsArchiving(true);
            setError(null);
            try {
              await customersService.archive(customerId);
              Alert.alert(
                t('customers.archiveConfirmTitle'),
                t('customers.archivedSuccess'),
                [
                  {
                    text: t('common.confirm'),
                    onPress: navigateBackToCustomers,
                  },
                ],
                { cancelable: false },
              );
            } catch (err) {
              setError(
                err instanceof ApiError ? err.message : t('common.error'),
              );
            } finally {
              isArchivingRef.current = false;
              setIsArchiving(false);
            }
          },
        },
      ],
    );
  };

  const handleRestore = () => {
    if (isRestoringRef.current || isRestoring) {
      return;
    }
    Alert.alert(
      t('customers.restoreConfirmTitle'),
      t('customers.restoreConfirmBody'),
      [
        { text: t('common.cancel'), style: 'cancel' },
        {
          text: t('customers.restoreAction'),
          onPress: async () => {
            if (isRestoringRef.current) {
              return;
            }
            isRestoringRef.current = true;
            setIsRestoring(true);
            setError(null);
            try {
              await customersService.restore(customerId);
              Alert.alert(
                t('customers.restoreConfirmTitle'),
                t('customers.restoredSuccess'),
                [
                  {
                    text: t('common.confirm'),
                    onPress: navigateBackToCustomers,
                  },
                ],
                { cancelable: false },
              );
            } catch (err) {
              setError(
                err instanceof ApiError ? err.message : t('common.error'),
              );
            } finally {
              isRestoringRef.current = false;
              setIsRestoring(false);
            }
          },
        },
      ],
    );
  };

  if (isLoading) {
    return <LoadingIndicator fullScreen />;
  }

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={customer?.display_name || customer?.name || t('customers.detailsTitle')}
        subtitle={customer?.code}
        showBack
        onBackPress={navigateBackToCustomers}
      />

      {error ? (
        <AppCard variant="secondary" style={styles.section}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {customer ? (
        <>
          <View style={styles.quickActions}>
            {customer.phone ? (
              <AppButton
                label={t('customers.callAction')}
                icon="call-outline"
                size="sm"
                variant="secondary"
                onPress={handleCall}
                style={styles.flexBtn}
              />
            ) : null}
            {customer.email ? (
              <AppButton
                label={t('customers.emailAction')}
                icon="mail-outline"
                size="sm"
                variant="secondary"
                onPress={handleEmail}
                style={styles.flexBtn}
              />
            ) : null}
            {canUpdate && customer.status !== 'archived' ? (
              <AppButton
                label={t('customers.editCustomer')}
                icon="create-outline"
                size="sm"
                variant="primary"
                onPress={() =>
                  navigation.navigate('CustomerForm', { customerId })
                }
                style={styles.flexBtn}
              />
            ) : null}
          </View>

          {summary ? (
            <AppCard style={styles.section}>
              <AppText variant="title" color="textPrimary" autoAlign>
                {t('customers.summaryTitle')}
              </AppText>
              <View style={styles.summaryGrid}>
                <View style={styles.statBox}>
                  <AppText variant="h3" color="primary">
                    {summary.project_count}
                  </AppText>
                  <AppText variant="caption" color="textMuted">
                    {t('customers.projectsCountLabel')}
                  </AppText>
                </View>
                <View style={styles.statBox}>
                  <AppText variant="h3" color="primary">
                    {summary.quotation_count}
                  </AppText>
                  <AppText variant="caption" color="textMuted">
                    {t('customers.quotationsCountLabel')}
                  </AppText>
                </View>
                <View style={styles.statBox}>
                  <AppText variant="h3" color="primary">
                    {summary.payment_count}
                  </AppText>
                  <AppText variant="caption" color="textMuted">
                    {t('customers.paymentsCountLabel')}
                  </AppText>
                </View>
              </View>
            </AppCard>
          ) : null}

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('customers.sectionContact')}
            </AppText>
            <AppText variant="label" color="textSecondary" autoAlign>
              {customer.name}
            </AppText>
            {customer.email ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {customer.email}
              </AppText>
            ) : null}
            {customer.phone ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {customer.phone}
              </AppText>
            ) : null}
            {customer.secondary_phone ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {customer.secondary_phone}
              </AppText>
            ) : null}
            {customer.address || customer.city ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {[customer.address, customer.city, customer.country]
                  .filter(Boolean)
                  .join(', ')}
              </AppText>
            ) : null}
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('customers.sectionFinancial')}
            </AppText>
            {customer.preferred_currency_code ? (
              <AppText variant="caption" color="textSecondary" autoAlign>
                {t('customers.currencyLabel')}:{' '}
                {customer.preferred_currency_code}
              </AppText>
            ) : null}
            {customer.payment_terms ? (
              <AppText variant="caption" color="textSecondary" autoAlign>
                {t('customers.paymentTermsLabel')}: {customer.payment_terms}
              </AppText>
            ) : null}
            {customer.credit_limit !== null &&
            customer.credit_limit !== undefined ? (
              <AppText variant="caption" color="textSecondary" autoAlign>
                {t('customers.creditLimitLabel')}: {customer.credit_limit}
              </AppText>
            ) : null}
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('customers.relatedProjectsTitle')}
            </AppText>
            {projects.length === 0 ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('customers.noProjectsLinked')}
              </AppText>
            ) : (
              projects.map(p => (
                <AppText key={p.id} variant="caption" color="textSecondary" autoAlign>
                  {p.code} — {p.name} ({p.status})
                </AppText>
              ))
            )}
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('customers.activityTitle')}
            </AppText>
            {activity.length === 0 ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('customers.noActivityYet')}
              </AppText>
            ) : (
              activity.map(item => (
                <AppText
                  key={item.id}
                  variant="caption"
                  color="textSecondary"
                  autoAlign
                >
                  {item.action} • {new Date(item.created_at).toLocaleDateString()}
                </AppText>
              ))
            )}
          </AppCard>

          {canDelete && customer.status !== 'archived' ? (
            <AppButton
              label={t('customers.archiveAction')}
              onPress={handleArchive}
              loading={isArchiving}
              disabled={isArchiving}
              variant="danger"
              fullWidth
              icon="archive-outline"
              style={styles.archiveBtn}
            />
          ) : null}

          {canUpdate && customer.status === 'archived' ? (
            <AppButton
              label={t('customers.restoreAction')}
              onPress={handleRestore}
              loading={isRestoring}
              disabled={isRestoring}
              variant="primary"
              fullWidth
              icon="refresh-outline"
              style={styles.archiveBtn}
            />
          ) : null}
        </>
      ) : null}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  section: {
    marginBottom: theme.spacing.md,
    gap: theme.spacing.xs,
  },
  quickActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
    marginBottom: theme.spacing.md,
  },
  flexBtn: {
    flex: 1,
    minWidth: 100,
  },
  summaryGrid: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    marginTop: theme.spacing.xs,
  },
  statBox: {
    alignItems: 'center',
    gap: theme.spacing.xxs,
  },
  archiveBtn: {
    marginTop: theme.spacing.sm,
    marginBottom: theme.spacing.xl,
  },
});

export default CustomerDetailsScreen;
