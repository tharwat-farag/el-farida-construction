import React, { useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService } from '../../../services/api';
import { theme } from '../../../theme';

const ContractApprovalScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'ContractApproval'>>();
  const { contractId } = route.params;
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      navigation.goBack();
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Action failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('quotations.contractsTitle')} />
      <AppCard style={styles.card}>
        <View style={styles.actions}>
          <AppButton label={t('quotations.approve')} loading={busy} onPress={() => run(() => quotationsService.approveContract(contractId))} />
          <AppButton label={t('quotations.activate')} variant="secondary" loading={busy} onPress={() => run(() => quotationsService.activateContract(contractId))} />
        </View>
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.sm },
  actions: { gap: theme.spacing.sm },
});

export default ContractApprovalScreen;
