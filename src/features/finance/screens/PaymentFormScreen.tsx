import React, { useEffect, useState } from 'react';
import {
  Alert,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import {
  customersService,
  financeService,
  materialsService,
  projectsService,
} from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../components/SearchablePicker';

const PaymentFormScreen = () => {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const [direction, setDirection] = useState<'incoming' | 'outgoing'>('incoming');
  const [customers, setCustomers] = useState<PickerOption[]>([]);
  const [suppliers, setSuppliers] = useState<PickerOption[]>([]);
  const [projects, setProjects] = useState<PickerOption[]>([]);
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [supplierId, setSupplierId] = useState<string | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [amount, setAmount] = useState('');
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [method, setMethod] = useState('bank_transfer');
  const [reference, setReference] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    customersService.list({ page: 1, page_size: 100 }).then(r =>
      setCustomers(r.items.map(c => ({ id: c.id, label: c.name, subtitle: c.code }))),
    ).catch(() => {});
    materialsService.listSuppliers({ page: 1, page_size: 100 }).then(r =>
      setSuppliers(r.items.map(s => ({ id: s.id, label: s.name, subtitle: s.code }))),
    ).catch(() => {});
    projectsService.list({ page: 1, page_size: 100 }).then(r =>
      setProjects(r.items.map(p => ({ id: p.id, label: p.name, subtitle: p.code }))),
    ).catch(() => {});
  }, []);

  const handleSave = async () => {
    if (!amount.trim() || Number(amount) <= 0) {
      Alert.alert(t('financeModule.newPayment'), 'Enter a positive payment amount.');
      return;
    }
    setSubmitting(true);
    try {
      await financeService.createPayment({
        direction,
        customer_id: direction === 'incoming' ? customerId ?? undefined : undefined,
        supplier_id: direction === 'outgoing' ? supplierId ?? undefined : undefined,
        project_id: projectId ?? undefined,
        amount: amount.trim(),
        currency_code: currencyCode.trim().toUpperCase(),
        payment_method: method.trim(),
        reference_number: reference.trim() || undefined,
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(t('financeModule.newPayment'), e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.newPayment')} />
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.toggleRow}>
          <TouchableOpacity
            style={[styles.toggleBtn, direction === 'incoming' && styles.toggleActive]}
            onPress={() => setDirection('incoming')}
          >
            <Text style={[styles.toggleText, direction === 'incoming' && styles.toggleTextActive]}>Incoming</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.toggleBtn, direction === 'outgoing' && styles.toggleActive]}
            onPress={() => setDirection('outgoing')}
          >
            <Text style={[styles.toggleText, direction === 'outgoing' && styles.toggleTextActive]}>Outgoing</Text>
          </TouchableOpacity>
        </View>
        {direction === 'incoming' ? (
          <SearchablePicker label="Customer (optional)" placeholder="Select customer" options={customers} selectedId={customerId} onSelect={o => setCustomerId(o.id)} />
        ) : (
          <SearchablePicker label="Supplier (optional)" placeholder="Select supplier" options={suppliers} selectedId={supplierId} onSelect={o => setSupplierId(o.id)} />
        )}
        <SearchablePicker label="Project (optional)" placeholder="Select project" options={projects} selectedId={projectId} onSelect={o => setProjectId(o.id)} />
        <Text style={styles.label}>Amount</Text>
        <TextInput style={styles.input} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>Currency</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
        <Text style={styles.label}>Method (cash / bank_transfer / cheque)</Text>
        <TextInput style={styles.input} value={method} onChangeText={setMethod} />
        <Text style={styles.label}>Reference (optional)</Text>
        <TextInput style={styles.input} value={reference} onChangeText={setReference} />
        <TouchableOpacity style={styles.saveBtn} onPress={handleSave} disabled={submitting}>
          <Text style={styles.saveBtnText}>{t('financeModule.saveDraft')}</Text>
        </TouchableOpacity>
      </ScrollView>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  content: { padding: theme.spacing.md, gap: theme.spacing.sm },
  toggleRow: { flexDirection: 'row', gap: theme.spacing.sm },
  toggleBtn: {
    flex: 1,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.radius.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.surface,
    alignItems: 'center',
  },
  toggleActive: { backgroundColor: theme.colors.primary, borderColor: theme.colors.primary },
  toggleText: { color: theme.colors.textSecondary, fontWeight: '600' },
  toggleTextActive: { color: theme.colors.background },
  label: { color: theme.colors.textSecondary, fontSize: 13, fontWeight: '600' },
  input: {
    backgroundColor: theme.colors.surface,
    color: theme.colors.textPrimary,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm + 2,
  },
  saveBtn: {
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.md,
    paddingVertical: theme.spacing.md,
    alignItems: 'center',
    marginTop: theme.spacing.sm,
  },
  saveBtnText: { color: theme.colors.background, fontWeight: '700', fontSize: 15 },
});

export default PaymentFormScreen;
