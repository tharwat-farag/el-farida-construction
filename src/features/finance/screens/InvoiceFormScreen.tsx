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
import {
  customersService,
  financeService,
  projectsService,
  type TaxRateDto,
} from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../components/SearchablePicker';

const todayStr = () => new Date().toISOString().slice(0, 10);

const InvoiceFormScreen = () => {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const [customers, setCustomers] = useState<PickerOption[]>([]);
  const [projects, setProjects] = useState<PickerOption[]>([]);
  const [taxes, setTaxes] = useState<TaxRateDto[]>([]);
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [taxRateId, setTaxRateId] = useState<string | null>(null);
  const [invoiceDate, setInvoiceDate] = useState(todayStr());
  const [dueDate, setDueDate] = useState(todayStr());
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [lineDesc, setLineDesc] = useState('');
  const [qty, setQty] = useState('1');
  const [unitPrice, setUnitPrice] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    customersService.list({ page: 1, page_size: 100 }).then(r =>
      setCustomers(r.items.map(c => ({ id: c.id, label: c.name, subtitle: c.code }))),
    ).catch(() => {});
    projectsService.list({ page: 1, page_size: 100 }).then(r =>
      setProjects(r.items.map(p => ({ id: p.id, label: p.name, subtitle: p.code }))),
    ).catch(() => {});
    financeService.listTaxRates().then(setTaxes).catch(() => {});
  }, []);

  const handleSave = async () => {
    if (!customerId || !lineDesc.trim() || !unitPrice.trim()) {
      Alert.alert(t('financeModule.newInvoice'), 'Select customer and enter line description and unit price.');
      return;
    }
    setSubmitting(true);
    try {
      await financeService.createInvoice({
        customer_id: customerId,
        project_id: projectId ?? undefined,
        invoice_date: invoiceDate,
        due_date: dueDate,
        currency_code: currencyCode.trim().toUpperCase(),
        lines: [
          {
            description: lineDesc.trim(),
            quantity: qty || '1',
            unit_price: unitPrice.trim(),
            tax_rate_id: taxRateId ?? undefined,
          },
        ],
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(t('financeModule.newInvoice'), e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.newInvoice')} />
      <ScrollView contentContainerStyle={styles.content}>
        <SearchablePicker label="Customer" placeholder="Select customer" options={customers} selectedId={customerId} onSelect={o => setCustomerId(o.id)} />
        <SearchablePicker label="Project (optional)" placeholder="Select project" options={projects} selectedId={projectId} onSelect={o => setProjectId(o.id)} />
        <Text style={styles.label}>Invoice Date (YYYY-MM-DD)</Text>
        <TextInput style={styles.input} value={invoiceDate} onChangeText={setInvoiceDate} />
        <Text style={styles.label}>Due Date (YYYY-MM-DD)</Text>
        <TextInput style={styles.input} value={dueDate} onChangeText={setDueDate} />
        <Text style={styles.label}>Currency</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
        <Text style={styles.label}>Line Description</Text>
        <TextInput style={styles.input} value={lineDesc} onChangeText={setLineDesc} placeholder="Progress Billing #1" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>Quantity</Text>
        <TextInput style={styles.input} value={qty} onChangeText={setQty} keyboardType="decimal-pad" />
        <Text style={styles.label}>Unit Price</Text>
        <TextInput style={styles.input} value={unitPrice} onChangeText={setUnitPrice} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
        <SearchablePicker
          label="Tax Rate (optional)"
          placeholder="Select tax rate"
          options={taxes.map(tx => ({ id: tx.id, label: `${tx.code} (${tx.rate_percent}%)`, subtitle: tx.name_en }))}
          selectedId={taxRateId}
          onSelect={o => setTaxRateId(o.id)}
        />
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

export default InvoiceFormScreen;
