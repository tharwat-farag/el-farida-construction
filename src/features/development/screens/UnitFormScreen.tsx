import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity } from 'react-native';
import { useNavigation } from '@react-navigation/native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { realEstateService } from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../../finance/components/SearchablePicker';

const UnitFormScreen = () => {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const [projects, setProjects] = useState<PickerOption[]>([]);
  const [devProjectId, setDevProjectId] = useState<string | null>(null);
  const [unitCode, setUnitCode] = useState('');
  const [areaSqm, setAreaSqm] = useState('');
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [listPrice, setListPrice] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    realEstateService
      .listDevelopmentProjects()
      .then(rows => setProjects(rows.map(p => ({ id: p.id, label: `${p.code} — ${p.name}`, subtitle: p.status }))))
      .catch(() => {});
  }, []);

  const handleSave = async () => {
    if (!devProjectId || !unitCode.trim() || !areaSqm.trim() || !listPrice.trim()) {
      Alert.alert(t('realEstate.unitsTitle'), t('realEstate.unitValidation'));
      return;
    }
    setSaving(true);
    try {
      await realEstateService.createUnit({
        development_project_id: devProjectId,
        unit_code: unitCode.trim(),
        area_sqm: areaSqm.trim(),
        currency_code: currencyCode.trim().toUpperCase(),
        list_price: listPrice.trim(),
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(
        t('realEstate.unitsTitle'),
        e instanceof Error ? e.message : t('realEstate.unitError'),
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('realEstate.unitsTitle')} />
      <ScrollView contentContainerStyle={styles.content}>
        <SearchablePicker
          label={t('realEstate.developmentProject')}
          placeholder={t('realEstate.selectProject')}
          options={projects}
          selectedId={devProjectId}
          onSelect={o => setDevProjectId(o.id)}
        />
        <Text style={styles.label}>{t('realEstate.unitCode')}</Text>
        <TextInput style={styles.input} value={unitCode} onChangeText={setUnitCode} placeholder="A-101" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>{t('realEstate.areaSqm')}</Text>
        <TextInput style={styles.input} value={areaSqm} onChangeText={setAreaSqm} keyboardType="decimal-pad" placeholder="140" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>{t('realEstate.currencyLabel')}</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
        <Text style={styles.label}>{t('realEstate.listPrice')}</Text>
        <TextInput style={styles.input} value={listPrice} onChangeText={setListPrice} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
        <TouchableOpacity style={styles.saveBtn} onPress={handleSave} disabled={saving}>
          <Text style={styles.saveBtnText}>{t('realEstate.saveUnit')}</Text>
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

export default UnitFormScreen;
