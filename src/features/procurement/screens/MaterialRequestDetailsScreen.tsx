import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import {
  ApiError,
  procurementService,
  type MaterialRequestDetailDto,
  type PurchaseOrderDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const MaterialRequestDetailsScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'MaterialRequestDetails'>) => {
  const { mrId } = route.params;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const canSubmit = hasPermission('material_requests.submit');
  const canApprove = hasPermission('material_requests.approve');
  const canReject = hasPermission('material_requests.reject');
  const canReturn = hasPermission('material_requests.return');
  const canConvert = hasPermission('inventory.receive');

  const [detail, setDetail] = useState<MaterialRequestDetailDto | null>(null);
  const [linkedPOs, setLinkedPOs] = useState<PurchaseOrderDto[]>([]);
  const [reason, setReason] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [mr, pos] = await Promise.all([
        procurementService.getMaterialRequest(mrId),
        procurementService.listPurchaseOrders({ material_request_id: mrId }).catch(() => []),
      ]);
      setDetail(mr);
      setLinkedPOs(pos);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [mrId, t]);

  useFocusEffect(
    useCallback(() => {
      loadData();
    }, [loadData]),
  );

  const runAction = async (fn: () => Promise<MaterialRequestDetailDto>) => {
    setIsBusy(true);
    setError(null);
    try {
      const updated = await fn();
      setDetail(updated);
      setReason('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsBusy(false);
    }
  };

  if (isLoading) {
    return (
      <ScreenContainer>
        <AppHeader
          title={t('procurement.materialRequestDetailsTitle')}
          onBackPress={() => navigation.goBack()}
        />
        <LoadingIndicator />
      </ScreenContainer>
    );
  }

  return (
    <ScreenContainer scrollable contentContainerStyle={styles.container}>
      <AppHeader
        title={detail?.request_number ?? t('procurement.materialRequestDetailsTitle')}
        onBackPress={() => navigation.goBack()}
      />

      {error ? (
        <AppCard variant="secondary">
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {detail ? (
        <>
          <AppCard style={styles.section}>
            <View style={styles.rowBetween}>
              <AppText variant="title" color="textPrimary">
                {detail.request_number}
              </AppText>
              <AppText variant="caption" color="primary">
                {detail.status}
              </AppText>
            </View>
            <AppText variant="caption" color="textMuted" autoAlign>
              {t('procurement.priorityLabel')}: {detail.priority}
            </AppText>
            {detail.required_date ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('procurement.requiredDateLabel')}: {detail.required_date}
              </AppText>
            ) : null}
            {detail.justification ? (
              <AppText variant="label" color="textSecondary" autoAlign>
                {detail.justification}
              </AppText>
            ) : null}
            {detail.rejection_reason ? (
              <AppText variant="caption" color="error" autoAlign>
                {detail.rejection_reason}
              </AppText>
            ) : null}
            {detail.return_reason ? (
              <AppText variant="caption" color="warning" autoAlign>
                {detail.return_reason}
              </AppText>
            ) : null}
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('procurement.linesSection')} ({detail.lines.length})
            </AppText>
            {detail.lines.map(ln => (
              <View key={ln.id} style={styles.lineRow}>
                <AppText variant="caption" color="textSecondary" autoAlign>
                  {t('procurement.requestedQty')}: {ln.requested_qty} ·{' '}
                  {t('procurement.approvedQty')}: {ln.approved_qty} ·{' '}
                  {t('procurement.orderedQty')}: {ln.ordered_qty}
                </AppText>
                <AppText variant="caption" color="primary">
                  {ln.line_status}
                </AppText>
              </View>
            ))}
          </AppCard>

          {(detail.status === 'draft' || detail.status === 'returned') && canSubmit ? (
            <AppButton
              label={t('procurement.submitAction')}
              loading={isBusy}
              fullWidth
              onPress={() => runAction(() => procurementService.submitMaterialRequest(mrId))}
            />
          ) : null}

          {detail.status === 'submitted' && (canApprove || canReject || canReturn) ? (
            <AppCard style={styles.section}>
              <AppInput
                label={t('procurement.reasonPlaceholder')}
                value={reason}
                onChangeText={setReason}
                placeholder={t('procurement.reasonPlaceholder')}
              />
              <View style={styles.actionRow}>
                {canApprove ? (
                  <AppButton
                    label={t('procurement.approveAction')}
                    size="sm"
                    disabled={isBusy}
                    onPress={() =>
                      runAction(() => procurementService.approveMaterialRequest(mrId, {}))
                    }
                  />
                ) : null}
                {canReturn ? (
                  <AppButton
                    label={t('procurement.returnAction')}
                    size="sm"
                    variant="outline"
                    disabled={isBusy || reason.trim().length < 3}
                    onPress={() =>
                      runAction(() =>
                        procurementService.returnMaterialRequest(mrId, reason.trim()),
                      )
                    }
                  />
                ) : null}
                {canReject ? (
                  <AppButton
                    label={t('procurement.rejectAction')}
                    size="sm"
                    variant="secondary"
                    disabled={isBusy || reason.trim().length < 3}
                    onPress={() =>
                      runAction(() =>
                        procurementService.rejectMaterialRequest(mrId, reason.trim()),
                      )
                    }
                  />
                ) : null}
              </View>
            </AppCard>
          ) : null}

          {(detail.status === 'approved' || detail.status === 'partially_approved') && canConvert ? (
            <AppButton
              label={t('procurement.convertToPO')}
              fullWidth
              variant="secondary"
              onPress={() => navigation.navigate('ConvertMRToPO', { mrId })}
            />
          ) : null}

          {linkedPOs.length > 0 ? (
            <AppCard style={styles.section}>
              <AppText variant="title" color="textPrimary" autoAlign>
                {t('procurement.linkedPOs')} ({linkedPOs.length})
              </AppText>
              {linkedPOs.map(po => (
                <View key={po.id} style={styles.rowBetween}>
                  <AppText variant="caption" color="textSecondary">
                    {po.po_number} · {po.status}
                  </AppText>
                  <AppText variant="caption" color="primary">
                    {po.total_amount} {po.currency_code}
                  </AppText>
                </View>
              ))}
            </AppCard>
          ) : null}

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('procurement.historySection')} ({detail.history.length})
            </AppText>
            {detail.history.map(h => (
              <AppText key={h.id} variant="caption" color="textMuted" autoAlign>
                {h.from_status ?? '—'} → {h.to_status}
                {h.reason ? ` (${h.reason})` : ''}
              </AppText>
            ))}
          </AppCard>
        </>
      ) : null}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  container: {
    gap: theme.spacing.md,
    paddingBottom: theme.spacing.xl,
  },
  section: {
    gap: theme.spacing.sm,
  },
  rowBetween: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  lineRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: theme.spacing.xs,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.colors.border,
  },
  actionRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
  },
});

export default MaterialRequestDetailsScreen;
