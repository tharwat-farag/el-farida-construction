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

const BudgetFormScreen = () => {
  const { t, isRTL } = useTranslation();
  const navigation = useNavigation();
  const [projects, setProjects] = useState<PickerOption[]>([]);
  const [costCenters, setCostCenters] = useState<PickerOption[]>([]);
  const [nameEn, setNameEn] = useState('');
  const [nameAr, setNameAr] = useState('');
  const [projectId, setProjectId] = useState<string | null>(null);
  const [costCenterId, setCostCenterId] = useState<string | null>(null);
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [lineDesc, setLineDesc] = useState('Direct Project Costs');
  const [planned, setPlanned] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    projectsService.list({ page: 1, page_size: 100 }).then(r =>
      setProjects(r.items.map(p => ({ id: p.id, label: p.name, subtitle: p.code }))),
    ).catch(() => {});
    financeService.listCostCenters().then(rows =>
      setCostCenters(rows.map(c => ({ id: c.id, label: (isRTL && c.name_ar) || c.name_en, subtitle: c.code }))),
    ).catch(() => {});
  }, [isRTL]);

  const handleSave = async () => {
    if (!nameEn.trim() || !planned.trim()) {
      Alert.alert(t('financeModule.newBudget'), 'Enter budget name and planned amount.');
      return;
    }
    setSubmitting(true);
    try {
      await financeService.createBudget({
        name_en: nameEn.trim(),
        name_ar: nameAr.trim() || undefined,
        budget_type: projectId ? 'project' : 'annual',
        project_id: projectId ?? undefined,
        cost_center_id: costCenterId ?? undefined,
        currency_code: currencyCode.trim().toUpperCase(),
        lines: [{ description: lineDesc.trim() || 'Budget Line', planned_amount: planned.trim() }],
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(t('financeModule.newBudget'), e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.newBudget')} />
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.label}>Budget Name (EN)</Text>
        <TextInput style={styles.input} value={nameEn} onChangeText={setNameEn} />
        <Text style={styles.label}>Budget Name (AR, optional)</Text>
        <TextInput style={styles.input} value={nameAr} onChangeText={setNameAr} />
        <SearchablePicker label="Project (optional)" placeholder="Select project" options={projects} selectedId={projectId} onSelect={o => setProjectId(o.id)} />
        <SearchablePicker label="Cost Center (optional)" placeholder="Select cost center" options={costCenters} selectedId={costCenterId} onSelect={o => setCostCenterId(o.id)} />
        <Text style={styles.label}>Currency</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
        <Text style={styles.label}>Line Description</Text>
        <TextInput style={styles.input} value={lineDesc} onChangeText={setLineDesc} />
        <Text style={styles.label}>Planned Amount</Text>
        <TextInput style={styles.input} value={planned} onChangeText={setPlanned} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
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

export default BudgetFormScreen;
