import React, { useCallback, useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type QuotationDetailDto } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const QuotationDetailsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'QuotationDetails'>>();
  const { quotationId } = route.params;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const [qt, setQt] = useState<QuotationDetailDto | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setQt(await quotationsService.getById(quotationId));
    } catch {
      setQt(null);
    } finally {
      setLoading(false);
    }
  }, [quotationId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  const runAction = async (fn: () => Promise<QuotationDetailDto>) => {
    try {
      setQt(await fn());
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Action failed.');
    }
  };

  if (loading) return <ScreenContainer><LoadingIndicator /></ScreenContainer>;
  if (!qt) return <ScreenContainer><EmptyState title={t('quotations.title')} message={t('quotations.empty')} /></ScreenContainer>;

  const rev = qt.current_revision;
  return (
    <ScreenContainer scrollable>
      <AppHeader title={qt.title ?? qt.quotation_number} subtitle={`${qt.quotation_number} • Rev ${rev.revision_number} • ${qt.status.toUpperCase()}`} />
      <AppCard style={styles.card}>
        <AppText variant="caption" color="textSecondary">Customer: {qt.customer_name ?? '-'}</AppText>
        <AppText variant="caption" color="textSecondary">Project: {qt.project_name ?? '-'}</AppText>
        <AppText variant="caption" color="textMuted">Subtotal: {rev.currency_code} {Number(rev.subtotal).toLocaleString()}</AppText>
        <AppText variant="caption" color="textMuted">Discount: {rev.currency_code} {Number(rev.discount_amount).toLocaleString()}</AppText>
        <AppText variant="caption" color="textMuted">Tax: {rev.currency_code} {Number(rev.tax_amount).toLocaleString()}</AppText>
        <AppText variant="title" color="primary">Total: {rev.currency_code} {Number(rev.total_amount).toLocaleString()}</AppText>
      </AppCard>
      <View style={styles.actions}>
        <AppButton label={t('quotations.itemsTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('QuotationItems', { quotationId: qt.id })} />
        <AppButton label={t('quotations.revisionsTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('QuotationRevisions', { quotationId: qt.id })} />
        <AppButton label={t('quotations.previewTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('QuotationPreview', { quotationId: qt.id })} />
        {qt.status === 'draft' && hasPermission('quotations.submit') ? (
          <AppButton label={t('quotations.submit')} size="sm" onPress={() => runAction(() => quotationsService.submit(qt.id))} />
        ) : null}
        {(qt.status === 'pending_approval' || qt.status === 'draft') && hasPermission('quotations.approve') ? (
          <AppButton label={t('quotations.approvalTitle')} size="sm" onPress={() => navigation.navigate('QuotationApproval', { quotationId: qt.id })} />
        ) : null}
        {qt.status === 'approved' && hasPermission('quotations.send') ? (
          <AppButton label={t('quotations.send')} size="sm" onPress={() => runAction(() => quotationsService.send(qt.id))} />
        ) : null}
        {qt.status === 'sent' ? (
          <AppButton label={t('quotations.accept')} size="sm" onPress={() => runAction(() => quotationsService.accept(qt.id))} />
        ) : null}
        {qt.status === 'accepted' && hasPermission('contracts.create') ? (
          <AppButton label={t('quotations.newContract')} size="sm" onPress={() => navigation.navigate('ContractForm', { quotationId: qt.id })} />
        ) : null}
      </View>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.xs, marginBottom: theme.spacing.md },
  actions: { gap: theme.spacing.sm },
});

export default QuotationDetailsScreen;
