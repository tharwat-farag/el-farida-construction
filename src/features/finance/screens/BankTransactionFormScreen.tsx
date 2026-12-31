import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { financeService } from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../components/SearchablePicker';

const TX_TYPES: ('deposit' | 'withdrawal' | 'transfer' | 'charge')[] = [
  'deposit',
  'withdrawal',
  'transfer',
  'charge',
];

const BankTransactionFormScreen = () => {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const [bankAccounts, setBankAccounts] = useState<PickerOption[]>([]);
  const [bankAccountId, setBankAccountId] = useState<string | null>(null);
  const [txType, setTxType] = useState<'deposit' | 'withdrawal' | 'transfer' | 'charge'>('deposit');
  const [amount, setAmount] = useState('');
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [description, setDescription] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    financeService
      .listBankAccounts()
      .then(rows =>
        setBankAccounts(
          rows.map(b => ({
            id: b.id,
            label: `${b.bank_name} — ${b.account_name}`,
            subtitle: `${b.current_balance} ${b.currency_code}`,
          })),
        ),
      )
      .catch(() => {});
  }, []);

  const handleSave = async () => {
    if (!bankAccountId || !amount.trim() || !description.trim()) {
      Alert.alert(t('financeModule.cashAndBank'), 'Select bank account and enter amount and description.');
      return;
    }
    setSaving(true);
    try {
      await financeService.createBankTransaction({
        bank_account_id: bankAccountId,
        tx_type: txType,
        tx_date: new Date().toISOString().slice(0, 10),
        amount: amount.trim(),
        currency_code: currencyCode.trim().toUpperCase(),
        description: description.trim(),
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(t('financeModule.cashAndBank'), e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title="Bank Transaction" />
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.chipRow}>
          {TX_TYPES.map(tp => (
            <TouchableOpacity
              key={tp}
              style={[styles.chip, txType === tp && styles.chipActive]}
              onPress={() => setTxType(tp)}
            >
              <Text style={[styles.chipText, txType === tp && styles.chipTextActive]}>{tp}</Text>
            </TouchableOpacity>
          ))}
        </View>
        <SearchablePicker
          label="Bank Account"
          placeholder="Select bank account"
          options={bankAccounts}
          selectedId={bankAccountId}
          onSelect={o => setBankAccountId(o.id)}
        />
        <Text style={styles.label}>Amount</Text>
        <TextInput style={styles.input} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>Currency</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
        <Text style={styles.label}>Description</Text>
        <TextInput style={styles.input} value={description} onChangeText={setDescription} placeholder="Deposit / wire fee" placeholderTextColor={theme.colors.textMuted} />
        <TouchableOpacity style={styles.saveBtn} onPress={handleSave} disabled={saving}>
          <Text style={styles.saveBtnText}>{t('financeModule.saveDraft')}</Text>
        </TouchableOpacity>
      </ScrollView>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  content: { padding: theme.spacing.md, gap: theme.spacing.sm },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: theme.spacing.xs },
  chip: {
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.sm,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: 6,
  },
  chipActive: { backgroundColor: theme.colors.primary, borderColor: theme.colors.primary },
  chipText: { color: theme.colors.textSecondary, fontSize: 12, textTransform: 'uppercase' },
  chipTextActive: { color: theme.colors.background, fontWeight: '700' },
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

export default BankTransactionFormScreen;
