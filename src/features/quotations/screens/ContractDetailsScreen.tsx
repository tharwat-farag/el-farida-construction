import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type ContractDto } from '../../../services/api';
import { theme } from '../../../theme';

const ContractDetailsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'ContractDetails'>>();
  const { contractId } = route.params;
  const { t } = useTranslation();

  const [contract, setContract] = useState<ContractDto | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setContract(await quotationsService.getContract(contractId));
    } catch {
      setContract(null);
    } finally {
      setLoading(false);
    }
  }, [contractId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  if (loading) return <ScreenContainer><LoadingIndicator /></ScreenContainer>;
  if (!contract) return <ScreenContainer><EmptyState title={t('quotations.contractsTitle')} message={t('quotations.empty')} /></ScreenContainer>;

  return (
    <ScreenContainer scrollable>
      <AppHeader title={contract.title} subtitle={`${contract.contract_number} • ${contract.status.toUpperCase()}`} />
      <AppCard style={styles.card}>
        <AppText variant="caption" color="textSecondary">Customer: {contract.customer_name ?? '-'}</AppText>
        <AppText variant="caption" color="textSecondary">Project: {contract.project_name ?? '-'}</AppText>
        <AppText variant="title" color="primary">{contract.currency_code} {Number(contract.contract_value).toLocaleString()}</AppText>
        <AppText variant="caption" color="textMuted">Retention: {contract.retention_percent}% ({contract.currency_code} {Number(contract.retention_amount).toLocaleString()})</AppText>
      </AppCard>
      <View style={styles.actions}>
        <AppButton label={t('quotations.paymentScheduleTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('ContractPaymentSchedule', { contractId: contract.id })} />
        <AppButton label={t('quotations.amendmentsTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('ContractAmendments', { contractId: contract.id })} />
        <AppButton label={t('quotations.approvalTitle')} size="sm" onPress={() => navigation.navigate('ContractApproval', { contractId: contract.id })} />
      </View>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.xs, marginBottom: theme.spacing.md },
  actions: { gap: theme.spacing.sm },
});

export default ContractDetailsScreen;
