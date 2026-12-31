import React, { useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService } from '../../../services/api';
import { theme } from '../../../theme';

const QuotationApprovalScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'QuotationApproval'>>();
  const { quotationId } = route.params;
  const { t } = useTranslation();
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);

  const handleApprove = async () => {
    setBusy(true);
    try {
      await quotationsService.approve(quotationId);
      navigation.goBack();
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Approval failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async () => {
    if (!reason.trim()) {
      Alert.alert('Validation', 'Please provide a rejection reason.');
      return;
    }
    setBusy(true);
    try {
      await quotationsService.reject(quotationId, reason.trim());
      navigation.goBack();
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Rejection failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('quotations.approvalTitle')} />
      <AppCard style={styles.card}>
        <AppInput label="Rejection Reason (required if rejecting)" value={reason} onChangeText={setReason} multiline />
        <View style={styles.row}>
          <AppButton label={t('quotations.approve')} loading={busy} style={styles.flex} onPress={() => handleApprove()} />
          <AppButton label={t('quotations.reject')} variant="outline" loading={busy} style={styles.flex} onPress={() => handleReject()} />
        </View>
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.sm },
  row: { flexDirection: 'row', gap: theme.spacing.sm },
  flex: { flex: 1 },
});

export default QuotationApprovalScreen;
