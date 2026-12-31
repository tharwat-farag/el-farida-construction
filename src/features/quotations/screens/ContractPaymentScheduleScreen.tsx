import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type ContractScheduleSummaryDto } from '../../../services/api';
import { theme } from '../../../theme';

const ContractPaymentScheduleScreen = () => {
  const route = useRoute<RouteProp<MainStackParamList, 'ContractPaymentSchedule'>>();
  const { t } = useTranslation();
  const [sched, setSched] = useState<ContractScheduleSummaryDto | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setSched(await quotationsService.getPaymentSchedule(route.params.contractId));
    } catch {
      setSched(null);
    } finally {
      setLoading(false);
    }
  }, [route.params.contractId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  if (loading) return <ScreenContainer><LoadingIndicator /></ScreenContainer>;

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('quotations.paymentScheduleTitle')} />
      {sched ? (
        <AppCard style={styles.summary}>
          <AppText variant="caption" color="textSecondary">Contract Value: {sched.currency_code} {Number(sched.contract_value).toLocaleString()}</AppText>
          <AppText variant="caption" color="primary">Scheduled: {sched.currency_code} {Number(sched.scheduled_total).toLocaleString()}</AppText>
          <AppText variant="caption" color={sched.is_balanced ? 'primary' : 'warning'}>
            Remaining: {sched.currency_code} {Number(sched.remaining_unallocated).toLocaleString()}
          </AppText>
        </AppCard>
      ) : null}
      <FlatList
        data={sched?.entries ?? []}
        keyExtractor={item => item.id}
        contentContainerStyle={styles.list}
        ListEmptyComponent={<EmptyState title={t('quotations.paymentScheduleTitle')} message={t('quotations.empty')} />}
        renderItem={({ item }) => (
          <AppCard style={styles.card}>
            <View style={styles.row}>
              <AppText variant="label" color="textPrimary">#{item.sequence_number} {item.description}</AppText>
              <AppText variant="caption" color="primary">{item.currency_code} {Number(item.amount).toLocaleString()}</AppText>
            </View>
            <AppText variant="caption" color="textMuted">{item.payment_type.toUpperCase()} • {item.status.toUpperCase()}</AppText>
          </AppCard>
        )}
      />
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  summary: { gap: 4, marginBottom: theme.spacing.sm },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  row: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default ContractPaymentScheduleScreen;
