import React, { useState } from 'react';
import { Alert, StyleSheet } from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService } from '../../../services/api';
import { theme } from '../../../theme';

const ContractFormScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'ContractForm'>>();
  const { t } = useTranslation();

  const [quotationId, setQuotationId] = useState(route.params?.quotationId ?? '');
  const [title, setTitle] = useState('');
  const [retentionPct, setRetentionPct] = useState('5');
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    if (!quotationId.trim()) {
      Alert.alert('Validation', 'Accepted Quotation ID is required.');
      return;
    }
    setSaving(true);
    try {
      const created = await quotationsService.createContractFromQuotation({
        quotation_id: quotationId.trim(),
        title: title.trim() || undefined,
        retention_percent: retentionPct || '0',
      });
      navigation.replace('ContractDetails', { contractId: created.id });
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Contract creation failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('quotations.newContract')} />
      <AppCard style={styles.card}>
        <AppInput label="Accepted Quotation ID" value={quotationId} onChangeText={setQuotationId} />
        <AppInput label="Contract Title (Optional)" value={title} onChangeText={setTitle} />
        <AppInput label="Retention %" value={retentionPct} onChangeText={setRetentionPct} keyboardType="decimal-pad" />
        <AppButton label={t('quotations.save')} loading={saving} fullWidth onPress={() => handleSave()} />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.sm },
});

export default ContractFormScreen;
