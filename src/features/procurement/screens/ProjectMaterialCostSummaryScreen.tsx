import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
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
  type ProjectMaterialCostSummaryDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const ProjectMaterialCostSummaryScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'ProjectMaterialCostSummary'>) => {
  const { projectId, projectName } = route.params;
  const { t, language } = useTranslation();

  const [summary, setSummary] = useState<ProjectMaterialCostSummaryDto | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await procurementService.getProjectMaterialCostSummary(projectId);
      setSummary(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId, t]);

  useFocusEffect(
    useCallback(() => {
      loadData();
    }, [loadData]),
  );

  return (
    <ScreenContainer scrollable contentContainerStyle={styles.container}>
      <AppHeader
        title={projectName ? `${t('procurement.costSummaryTitle')} — ${projectName}` : t('procurement.costSummaryTitle')}
        onBackPress={() => navigation.goBack()}
      />

      {error ? (
        <AppCard variant="secondary">
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {isLoading ? (
        <LoadingIndicator />
      ) : !summary ? null : (
        <>
          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('procurement.countsSummary')}
            </AppText>
            <AppText variant="caption" color="textSecondary" autoAlign>
              MR: {summary.mr_count} · PO: {summary.po_count} · GRN: {summary.grn_count} ·{' '}
              {t('procurement.issued')}: {summary.issue_movement_count} ·{' '}
              {t('procurement.reversed')}: {summary.reversal_movement_count}
            </AppText>
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('procurement.totalsByCurrency')}
            </AppText>
            {summary.totals_by_currency.length === 0 ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('procurement.emptyCostSummary')}
              </AppText>
            ) : (
              summary.totals_by_currency.map(tot => (
                <View key={tot.currency_code} style={styles.currencyBlock}>
                  <AppText variant="label" color="primary" autoAlign>
                    {tot.currency_code}
                  </AppText>
                  <AppText variant="caption" color="textSecondary" autoAlign>
                    {t('procurement.poOrdered')}: {tot.po_ordered_amount} ·{' '}
                    {t('procurement.grnReceived')}: {tot.po_received_amount}
                  </AppText>
                  <AppText variant="caption" color="textSecondary" autoAlign>
                    {t('procurement.issued')}: {tot.issued_cost} ·{' '}
                    {t('procurement.reversed')}: {tot.reversed_cost}
                  </AppText>
                  <AppText variant="caption" color="textPrimary" autoAlign>
                    {t('procurement.netConsumed')}: {tot.net_consumed_cost}
                  </AppText>
                </View>
              ))
            )}
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('procurement.materialsBreakdown')} ({summary.materials.length})
            </AppText>
            {summary.materials.length === 0 ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('procurement.emptyCostSummary')}
              </AppText>
            ) : (
              summary.materials.map(m => (
                <View key={`${m.material_id}-${m.currency_code}`} style={styles.currencyBlock}>
                  <View style={styles.rowBetween}>
                    <AppText variant="label" color="textPrimary">
                      {m.material_code} —{' '}
                      {language === 'ar' && m.material_name_ar
                        ? m.material_name_ar
                        : m.material_name_en}
                    </AppText>
                    <AppText variant="caption" color="primary">
                      {m.currency_code}
                    </AppText>
                  </View>
                  <AppText variant="caption" color="textMuted" autoAlign>
                    MR: {m.mr_requested_qty} / {m.mr_approved_qty} / {m.mr_ordered_qty}
                  </AppText>
                  <AppText variant="caption" color="textSecondary" autoAlign>
                    {t('procurement.poOrdered')}: {m.po_ordered_qty} ({m.po_ordered_amount}) ·{' '}
                    {t('procurement.grnReceived')}: {m.po_received_qty} ({m.po_received_amount})
                  </AppText>
                  <AppText variant="caption" color="textPrimary" autoAlign>
                    {t('procurement.netConsumed')}: {m.net_consumed_qty} ({m.net_consumed_cost})
                  </AppText>
                </View>
              ))
            )}
          </AppCard>
        </>
      )}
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
  currencyBlock: {
    gap: theme.spacing.xs,
    paddingVertical: theme.spacing.xs,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.colors.border,
  },
  rowBetween: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
});

export default ProjectMaterialCostSummaryScreen;
