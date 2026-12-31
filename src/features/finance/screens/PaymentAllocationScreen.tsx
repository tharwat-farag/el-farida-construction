import React, { useEffect, useMemo, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { financeService, type PaymentDto } from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../components/SearchablePicker';

const PaymentAllocationScreen = () => {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const [targetType, setTargetType] = useState<'customer_invoice' | 'supplier_bill'>('customer_invoice');
  const [allPayments, setAllPayments] = useState<PaymentDto[]>([]);
  const [invoices, setInvoices] = useState<PickerOption[]>([]);
  const [bills, setBills] = useState<PickerOption[]>([]);
  const [paymentId, setPaymentId] = useState<string | null>(null);
  const [targetId, setTargetId] = useState<string | null>(null);
  const [amount, setAmount] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    financeService
      .listPayments()
      .then(rows => setAllPayments(rows))
      .catch(() => {});
    financeService
      .listInvoices()
      .then(rows =>
        setInvoices(
          rows
            .filter(i => Number(i.outstanding_amount) > 0 && i.status !== 'cancelled')
            .map(i => ({
              id: i.id,
              label: i.invoice_number,
              subtitle: `Outstanding: ${i.outstanding_amount} ${i.currency_code}`,
            })),
        ),
      )
      .catch(() => {});
    financeService
      .listSupplierBills()
      .then(rows =>
        setBills(
          rows
            .filter(b => Number(b.outstanding_amount) > 0 && b.status !== 'cancelled')
            .map(b => ({
              id: b.id,
              label: b.bill_number,
              subtitle: `Outstanding: ${b.outstanding_amount} ${b.currency_code}`,
            })),
        ),
      )
      .catch(() => {});
  }, []);

  const requiredDirection =
    targetType === 'customer_invoice' ? 'incoming' : 'outgoing';

  const payments = useMemo<PickerOption[]>(
    () =>
      allPayments
        .filter(
          p =>
            p.direction.toLowerCase() === requiredDirection &&
            Number(p.unallocated_amount) > 0,
        )
        .map(p => ({
          id: p.id,
          label: `${p.direction.toUpperCase()} — ${p.amount} ${p.currency_code}`,
          subtitle: `Unallocated: ${p.unallocated_amount} ${p.currency_code}`,
        })),
    [allPayments, requiredDirection],
  );

  const switchTargetType = (next: 'customer_invoice' | 'supplier_bill') => {
    if (next === targetType) {
      return;
    }
    setTargetType(next);
    setPaymentId(null);
    setTargetId(null);
  };

  const handleAllocate = async () => {
    if (!paymentId || !targetId || !amount.trim() || Number(amount) <= 0) {
      Alert.alert('Allocation', 'Select payment, target document, and enter a positive allocation amount.');
      return;
    }
    setSaving(true);
    try {
      await financeService.allocatePayment(paymentId, {
        target_type: targetType,
        target_id: targetId,
        allocated_amount: amount.trim(),
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert('Allocation', e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.paymentAllocation')} />
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.toggleRow}>
          <TouchableOpacity
            testID="alloc-toggle-invoices"
            style={[styles.toggleBtn, targetType === 'customer_invoice' && styles.toggleActive]}
            onPress={() => switchTargetType('customer_invoice')}
          >
            <Text style={[styles.toggleText, targetType === 'customer_invoice' && styles.toggleTextActive]}>
              {t('financeModule.invoices')}
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            testID="alloc-toggle-bills"
            style={[styles.toggleBtn, targetType === 'supplier_bill' && styles.toggleActive]}
            onPress={() => switchTargetType('supplier_bill')}
          >
            <Text style={[styles.toggleText, targetType === 'supplier_bill' && styles.toggleTextActive]}>
              {t('financeModule.supplierBills')}
            </Text>
          </TouchableOpacity>
        </View>
        <SearchablePicker
          label={
            targetType === 'customer_invoice'
              ? 'Incoming Payment (with unallocated balance)'
              : 'Outgoing Payment (with unallocated balance)'
          }
          placeholder="Select payment"
          options={payments}
          selectedId={paymentId}
          onSelect={o => setPaymentId(o.id)}
        />
        <SearchablePicker
          label={targetType === 'customer_invoice' ? 'Customer Invoice' : 'Supplier Bill'}
          placeholder="Select document"
          options={targetType === 'customer_invoice' ? invoices : bills}
          selectedId={targetId}
          onSelect={o => setTargetId(o.id)}
        />
        <Text style={styles.label}>Allocated Amount</Text>
        <TextInput
          testID="alloc-amount-input"
          style={styles.input}
          value={amount}
          onChangeText={setAmount}
          keyboardType="decimal-pad"
          placeholder="0.00"
          placeholderTextColor={theme.colors.textMuted}
        />
        <TouchableOpacity
          testID="alloc-save-btn"
          style={styles.saveBtn}
          onPress={handleAllocate}
          disabled={saving}
        >
          <Text style={styles.saveBtnText}>Allocate Payment</Text>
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

export default PaymentAllocationScreen;
