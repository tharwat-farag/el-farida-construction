import React, { useState } from 'react';
import { Alert, StyleSheet } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService } from '../../../services/api';
import { theme } from '../../../theme';

const SupplierFormScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [paymentTerms, setPaymentTerms] = useState('');
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    if (!name.trim()) {
      Alert.alert('Validation', 'Supplier name is required.');
      return;
    }
    setSaving(true);
    try {
      const created = await materialsService.createSupplier({
        name: name.trim(),
        phone: phone.trim() || undefined,
        email: email.trim() || undefined,
        payment_terms: paymentTerms.trim() || undefined,
      });
      navigation.replace('SupplierDetails', { supplierId: created.id });
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Save failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('inventory.addSupplier')} />
      <AppCard style={styles.card}>
        <AppInput label="Supplier Name" value={name} onChangeText={setName} />
        <AppInput label="Phone" value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
        <AppInput label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" />
        <AppInput label="Payment Terms" value={paymentTerms} onChangeText={setPaymentTerms} />
        <AppButton label={t('inventory.save')} loading={saving} fullWidth onPress={() => handleSave()} />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.sm },
});

export default SupplierFormScreen;
