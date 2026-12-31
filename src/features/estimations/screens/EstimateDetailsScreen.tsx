import React, { useCallback, useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  EmptyState,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import {
  estimatesService,
  type EstimateDetailDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const EstimateDetailsScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'EstimateDetails'>>();
  const { estimateId } = route.params;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const [estimate, setEstimate] = useState<EstimateDetailDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [secCode, setSecCode] = useState('');
  const [secName, setSecName] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await estimatesService.getById(estimateId);
      setEstimate(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load estimate.');
    } finally {
      setLoading(false);
    }
  }, [estimateId]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const handleRecalculate = async () => {
    setBusy(true);
    try {
      const updated = await estimatesService.calculate(estimateId);
      setEstimate(updated);
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Calculation failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = async () => {
    setBusy(true);
    try {
      const updated = await estimatesService.approve(estimateId);
      setEstimate(updated);
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Approval failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleRevise = async () => {
    setBusy(true);
    try {
      const rev = await estimatesService.revise(estimateId);
      navigation.navigate('EstimateDetails', { estimateId: rev.id });
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Revision failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleAddSection = async () => {
    if (!secCode.trim() || !secName.trim()) {
      return;
    }
    setBusy(true);
    try {
      await estimatesService.addSection(estimateId, {
        section_code: secCode.trim(),
        section_name: secName.trim(),
        display_order: (estimate?.sections.length ?? 0) + 1,
      });
      setSecCode('');
      setSecName('');
      await load();
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Failed to add section.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <ScreenContainer>
        <LoadingIndicator />
      </ScreenContainer>
    );
  }

  if (error || !estimate) {
    return (
      <ScreenContainer>
        <EmptyState
          title={t('estimation.emptyTitle')}
          message={error ?? 'Estimate not found.'}
          actionLabel={t('estimation.retry')}
          onActionPress={() => load()}
        />
      </ScreenContainer>
    );
  }

  const b = estimate.breakdown;
  const isImmutable =
    estimate.status === 'approved' || estimate.status === 'superseded';

  const row = (label: string, val: string, highlight = false) => (
    <View key={label} style={[styles.summaryRow, highlight && styles.summaryHighlight]}>
      <AppText
        variant={highlight ? 'label' : 'caption'}
        color={highlight ? 'textPrimary' : 'textSecondary'}
      >
        {label}
      </AppText>
      <AppText
        variant={highlight ? 'label' : 'body'}
        color={highlight ? 'primary' : 'textPrimary'}
      >
        {estimate.currency_code} {Number(val).toLocaleString()}
      </AppText>
    </View>
  );

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={estimate.title}
        subtitle={`${estimate.estimate_number ?? 'DRAFT'} • Rev ${estimate.revision_number} • ${estimate.status.toUpperCase()}`}
      />

      {isImmutable ? (
        <AppCard style={styles.noticeCard}>
          <AppText variant="caption" color="warning">
            {t('estimation.immutableNotice')}
          </AppText>
        </AppCard>
      ) : null}

      <AppCard style={styles.sectionCard}>
        <AppText variant="title" color="textPrimary">
          {t('estimation.summary')}
        </AppText>
        {row(t('estimation.materials'), b.material_cost_total)}
        {row(t('estimation.labor'), b.labor_cost_total)}
        {row(t('estimation.equipment'), b.equipment_cost_total)}
        {row(t('estimation.subcontracting'), b.subcontractor_cost_total)}
        {row(t('estimation.otherDirect'), b.other_direct_cost_total)}
        {row(t('estimation.directCost'), b.direct_cost, true)}
        {row(`${t('estimation.overhead')} (${b.overhead_percent}%)`, b.overhead_amount)}
        {row(`${t('estimation.contingency')} (${b.contingency_percent}%)`, b.contingency_amount)}
        {row(t('estimation.preTaxTotal'), b.pre_tax_total, true)}
        {row(`${t('estimation.profit')} (${b.profit_method} ${b.profit_percent}%)`, b.profit_amount)}
        {row(
          b.tax_applicable
            ? `${t('estimation.tax')} (${b.tax_percent}%)`
            : `${t('estimation.tax')} (0%)`,
          b.tax_amount,
        )}
        {row(t('estimation.finalTotal'), b.final_total, true)}
      </AppCard>

      <View style={styles.btnRow}>
        {!isImmutable && hasPermission('estimates.calculate') ? (
          <AppButton
            label={t('estimation.recalculate')}
            size="sm"
            variant="secondary"
            loading={busy}
            style={styles.flexBtn}
            onPress={() => handleRecalculate()}
          />
        ) : null}
        {!isImmutable && hasPermission('estimates.approve') ? (
          <AppButton
            label={t('estimation.approve')}
            size="sm"
            loading={busy}
            style={styles.flexBtn}
            onPress={() => handleApprove()}
          />
        ) : null}
        {hasPermission('estimates.revise') ? (
          <AppButton
            label={t('estimation.revise')}
            size="sm"
            variant="secondary"
            loading={busy}
            style={styles.flexBtn}
            onPress={() => handleRevise()}
          />
        ) : null}
      </View>

      <AppCard style={styles.sectionCard}>
        <AppText variant="title" color="textPrimary">
          {t('estimation.sections')} ({estimate.sections.length})
        </AppText>
        {estimate.sections.map(sec => (
          <View key={sec.id} style={styles.boqSection}>
            <View style={styles.sectionTop}>
              <AppText variant="label" color="textPrimary">
                {sec.section_code} — {sec.section_name}
              </AppText>
              <AppText variant="caption" color="primary">
                {estimate.currency_code} {Number(sec.subtotal_cost).toLocaleString()}
              </AppText>
            </View>
            {sec.items.map(item => (
              <View key={item.id} style={styles.itemRow}>
                <AppText variant="caption" color="textSecondary" style={styles.itemDesc}>
                  {item.item_code}: {item.description} ({Number(item.quantity)} {item.unit_code})
                </AppText>
                <AppText variant="caption" color="textPrimary">
                  {Number(item.total_cost).toLocaleString()}
                </AppText>
              </View>
            ))}
          </View>
        ))}

        {!isImmutable && hasPermission('boq.manage') ? (
          <View style={styles.addSectionBox}>
            <AppInput
              placeholder={t('estimation.sectionCode')}
              value={secCode}
              onChangeText={setSecCode}
            />
            <AppInput
              placeholder={t('estimation.sectionName')}
              value={secName}
              onChangeText={setSecName}
            />
            <AppButton
              label={t('estimation.addSection')}
              size="sm"
              loading={busy}
              onPress={() => handleAddSection()}
            />
          </View>
        ) : null}
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  noticeCard: {
    marginBottom: theme.spacing.sm,
    borderColor: theme.colors.warning,
  },
  sectionCard: {
    gap: theme.spacing.xs,
    marginBottom: theme.spacing.md,
  },
  summaryRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 3,
  },
  summaryHighlight: {
    borderTopWidth: 1,
    borderTopColor: theme.colors.border,
    paddingTop: theme.spacing.xs,
    marginTop: theme.spacing.xs,
  },
  btnRow: {
    flexDirection: 'row',
    gap: theme.spacing.xs,
    marginBottom: theme.spacing.md,
  },
  flexBtn: {
    flex: 1,
  },
  boqSection: {
    paddingVertical: theme.spacing.xs,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
    gap: 4,
  },
  sectionTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  itemRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: theme.spacing.sm,
    paddingLeft: theme.spacing.sm,
  },
  itemDesc: {
    flex: 1,
  },
  addSectionBox: {
    gap: theme.spacing.xs,
    marginTop: theme.spacing.sm,
  },
});

export default EstimateDetailsScreen;
