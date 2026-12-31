import React, { useState } from 'react';
import { Alert, StyleSheet } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const QuotationFormScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const currency = useAppStore(state => state.currency);

  const [title, setTitle] = useState('');
  const [customerId, setCustomerId] = useState('');
  const [projectId, setProjectId] = useState('');
  const [boqRevisionId, setBoqRevisionId] = useState('');
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    if (!title.trim() || !customerId.trim() || !projectId.trim()) {
      Alert.alert('Validation', 'Title, Customer ID, and Project ID are required.');
      return;
    }
    setSaving(true);
    try {
      const created = await quotationsService.create({
        title: title.trim(),
        customer_id: customerId.trim(),
        project_id: projectId.trim(),
        currency_code: currency,
        boq_revision_id: boqRevisionId.trim() || undefined,
      });
      navigation.replace('QuotationDetails', { quotationId: created.id });
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Save failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('quotations.newQuotation')} />
      <AppCard style={styles.card}>
        <AppInput label="Title" value={title} onChangeText={setTitle} />
        <AppInput label="Customer ID" value={customerId} onChangeText={setCustomerId} />
        <AppInput label="Project ID" value={projectId} onChangeText={setProjectId} />
        <AppInput label="BOQ Estimate ID (Optional)" value={boqRevisionId} onChangeText={setBoqRevisionId} />
        <AppButton label={t('quotations.save')} loading={saving} fullWidth onPress={() => handleSave()} />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.sm },
});

export default QuotationFormScreen;
