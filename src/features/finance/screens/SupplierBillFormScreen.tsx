import React, { useEffect, useState } from 'react';
import {
  Alert,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { financeService, materialsService, projectsService } from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../components/SearchablePicker';

const todayStr = () => new Date().toISOString().slice(0, 10);

const SupplierBillFormScreen = () => {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const [suppliers, setSuppliers] = useState<PickerOption[]>([]);
  const [projects, setProjects] = useState<PickerOption[]>([]);
  const [supplierId, setSupplierId] = useState<string | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [billDate, setBillDate] = useState(todayStr());
  const [dueDate, setDueDate] = useState(todayStr());
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [lineDesc, setLineDesc] = useState('');
  const [qty, setQty] = useState('1');
  const [unitPrice, setUnitPrice] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    materialsService.listSuppliers({ page: 1, page_size: 100 }).then(r =>
      setSuppliers(r.items.map(s => ({ id: s.id, label: s.name, subtitle: s.code }))),
    ).catch(() => {});
    projectsService.list({ page: 1, page_size: 100 }).then(r =>
      setProjects(r.items.map(p => ({ id: p.id, label: p.name, subtitle: p.code }))),
    ).catch(() => {});
  }, []);

  const handleSave = async () => {
    if (!supplierId || !lineDesc.trim() || !unitPrice.trim()) {
      Alert.alert(t('financeModule.newBill'), 'Select supplier and enter line description and unit price.');
      return;
    }
    setSubmitting(true);
    try {
      await financeService.createSupplierBill({
        supplier_id: supplierId,
        project_id: projectId ?? undefined,
        bill_date: billDate,
        due_date: dueDate,
        currency_code: currencyCode.trim().toUpperCase(),
        lines: [{ description: lineDesc.trim(), quantity: qty || '1', unit_price: unitPrice.trim() }],
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(t('financeModule.newBill'), e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.newBill')} />
      <ScrollView contentContainerStyle={styles.content}>
        <SearchablePicker label="Supplier" placeholder="Select supplier" options={suppliers} selectedId={supplierId} onSelect={o => setSupplierId(o.id)} />
        <SearchablePicker label="Project (optional)" placeholder="Select project" options={projects} selectedId={projectId} onSelect={o => setProjectId(o.id)} />
        <Text style={styles.label}>Bill Date (YYYY-MM-DD)</Text>
        <TextInput style={styles.input} value={billDate} onChangeText={setBillDate} />
        <Text style={styles.label}>Due Date (YYYY-MM-DD)</Text>
        <TextInput style={styles.input} value={dueDate} onChangeText={setDueDate} />
        <Text style={styles.label}>Currency</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
        <Text style={styles.label}>Line Description</Text>
        <TextInput style={styles.input} value={lineDesc} onChangeText={setLineDesc} placeholder="Material supply" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>Quantity</Text>
        <TextInput style={styles.input} value={qty} onChangeText={setQty} keyboardType="decimal-pad" />
        <Text style={styles.label}>Unit Price</Text>
        <TextInput style={styles.input} value={unitPrice} onChangeText={setUnitPrice} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
        <TouchableOpacity style={styles.saveBtn} onPress={handleSave} disabled={submitting}>
          <Text style={styles.saveBtnText}>{t('financeModule.saveDraft')}</Text>
        </TouchableOpacity>
      </ScrollView>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  content: { padding: theme.spacing.md, gap: theme.spacing.sm },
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

export default SupplierBillFormScreen;
