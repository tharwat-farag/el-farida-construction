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
import { financeService, projectsService } from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../components/SearchablePicker';

const ExpenseFormScreen = () => {
  const { t, isRTL } = useTranslation();
  const navigation = useNavigation();
  const [categories, setCategories] = useState<PickerOption[]>([]);
  const [projects, setProjects] = useState<PickerOption[]>([]);
  const [categoryId, setCategoryId] = useState<string | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [amount, setAmount] = useState('');
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [description, setDescription] = useState('');
  const [reference, setReference] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    financeService.listExpenseCategories().then(rows =>
      setCategories(rows.map(c => ({ id: c.id, label: (isRTL && c.name_ar) || c.name_en, subtitle: c.code }))),
    ).catch(() => {});
    projectsService.list({ page: 1, page_size: 100 }).then(r =>
      setProjects(r.items.map(p => ({ id: p.id, label: p.name, subtitle: p.code }))),
    ).catch(() => {});
  }, [isRTL]);

  const handleSave = async () => {
    if (!description.trim() || !amount.trim() || Number(amount) <= 0) {
      Alert.alert(t('financeModule.newExpense'), 'Enter description and positive amount.');
      return;
    }
    setSubmitting(true);
    try {
      await financeService.createExpense({
        category_id: categoryId ?? undefined,
        project_id: projectId ?? undefined,
        amount: amount.trim(),
        currency_code: currencyCode.trim().toUpperCase(),
        description: description.trim(),
        reference_number: reference.trim() || undefined,
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(t('financeModule.newExpense'), e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.newExpense')} />
      <ScrollView contentContainerStyle={styles.content}>
        <SearchablePicker label="Category (optional)" placeholder="Select category" options={categories} selectedId={categoryId} onSelect={o => setCategoryId(o.id)} />
        <SearchablePicker label="Project (optional)" placeholder="Select project" options={projects} selectedId={projectId} onSelect={o => setProjectId(o.id)} />
        <Text style={styles.label}>Description</Text>
        <TextInput style={styles.input} value={description} onChangeText={setDescription} placeholder="Site fuel / transport" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>Amount</Text>
        <TextInput style={styles.input} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>Currency</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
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

export default ExpenseFormScreen;
