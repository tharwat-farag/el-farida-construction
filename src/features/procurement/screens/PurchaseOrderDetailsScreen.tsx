import React, { useCallback, useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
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
  procurementService,
  type PurchaseOrderDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const PurchaseOrderDetailsScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'PurchaseOrderDetails'>) => {
  const { poId } = route.params;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);
  const canManage = hasPermission('inventory.manage');
  const canReceive = hasPermission('inventory.receive');

  const [po, setPo] = useState<PurchaseOrderDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setPo(await procurementService.getPurchaseOrder(poId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('procurement.loadError'));
    } finally {
      setLoading(false);
    }
  }, [poId, t]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const handleApprove = async () => {
    setSubmitting(true);
    try {
      const updated = await procurementService.approvePurchaseOrder(poId);
      setPo(updated);
    } catch (err) {
      Alert.alert(
        t('procurement.poDetailsTitle'),
        err instanceof ApiError ? err.message : t('common.error'),
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async () => {
    setSubmitting(true);
    try {
      const updated = await procurementService.cancelPurchaseOrder(poId);
      setPo(updated);
    } catch (err) {
      Alert.alert(
        t('procurement.poDetailsTitle'),
        err instanceof ApiError ? err.message : t('common.error'),
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('procurement.poDetailsTitle')}
        subtitle={po?.po_number}
        showBack
        onBackPress={() => navigation.goBack()}
      />
      {loading ? (
        <LoadingIndicator />
      ) : error || !po ? (
        <AppCard style={styles.card}>
          <AppText variant="body" color="error">
            {error ?? t('procurement.loadError')}
          </AppText>
          <AppButton
            label={t('common.retry')}
            size="sm"
            variant="secondary"
            onPress={load}
          />
        </AppCard>
      ) : (
        <View style={styles.container}>
          <AppCard style={styles.card}>
            <View style={styles.row}>
              <AppText variant="label" color="primary">
                {po.po_number}
              </AppText>
              <AppText variant="caption" color="textMuted">
                {po.status.toUpperCase()}
              </AppText>
            </View>
            <AppText variant="h2" color="textPrimary">
              {po.currency_code} {Number(po.total_amount).toLocaleString()}
            </AppText>
            <AppText variant="caption" color="textSecondary">
              {t('procurement.orderDate')}: {po.order_date}
            </AppText>
            {po.expected_delivery_date ? (
              <AppText variant="caption" color="textSecondary">
                {t('procurement.expectedDelivery')}: {po.expected_delivery_date}
              </AppText>
            ) : null}
            {po.notes ? (
              <AppText variant="body" color="textSecondary">
                {po.notes}
              </AppText>
            ) : null}
          </AppCard>

          <View style={styles.actions}>
            {po.material_request_id ? (
              <AppButton
                label={t('procurement.materialRequestDetailsTitle')}
                size="sm"
                variant="secondary"
                onPress={() =>
                  navigation.navigate('MaterialRequestDetails', {
                    mrId: po.material_request_id!,
                  })
                }
              />
            ) : null}
            <AppButton
              label={t('procurement.openGoodsReceipts')}
              size="sm"
              variant="secondary"
              onPress={() => navigation.navigate('GoodsReceipts', { poId: po.id })}
            />
            {canReceive && (po.status === 'approved' || po.status === 'partially_received') ? (
              <AppButton
                label={t('procurement.receivePO')}
                size="sm"
                onPress={() => navigation.navigate('ReceivePO', { poId: po.id })}
              />
            ) : null}
            {canManage && po.status === 'draft' ? (
              <AppButton
                label={t('procurement.approvePO')}
                size="sm"
                loading={submitting}
                onPress={handleApprove}
              />
            ) : null}
            {canManage && (po.status === 'draft' || po.status === 'approved') ? (
              <AppButton
                label={t('procurement.cancelPO')}
                size="sm"
                variant="danger"
                loading={submitting}
                onPress={handleCancel}
              />
            ) : null}
          </View>

          <AppText variant="label" color="textSecondary" autoAlign>
            {t('procurement.poLinesSection')}
          </AppText>
          {po.lines.map(line => (
            <AppCard key={line.id} style={styles.card}>
              <AppText variant="body" color="textPrimary">
                {line.description || line.material_id}
              </AppText>
              <View style={styles.row}>
                <AppText variant="caption" color="textSecondary">
                  {t('procurement.orderedVsReceived')}: {Number(line.received_qty)} /{' '}
                  {Number(line.ordered_qty)}
                </AppText>
                <AppText variant="caption" color="primary">
                  {po.currency_code} {Number(line.line_total).toLocaleString()}
                </AppText>
              </View>
            </AppCard>
          ))}
        </View>
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  container: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  actions: { gap: theme.spacing.xs },
});

export default PurchaseOrderDetailsScreen;
