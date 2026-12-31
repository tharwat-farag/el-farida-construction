import React, { useEffect, useState } from 'react';
import { Alert, Pressable, StyleSheet, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, AppText, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type UnitOfMeasureDto } from '../../../services/api';
import { theme } from '../../../theme';

const MaterialFormScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();

  const [uoms, setUoms] = useState<UnitOfMeasureDto[]>([]);
  const [unitId, setUnitId] = useState('');
  const [nameEn, setNameEn] = useState('');
  const [nameAr, setNameAr] = useState('');
  const [brand, setBrand] = useState('');
  const [wastage, setWastage] = useState('0');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    materialsService.listUoms().then(list => {
      setUoms(list);
      if (list.length > 0) setUnitId(list[0].id);
    }).catch(() => {});
  }, []);

  const handleSave = async () => {
    if (!nameEn.trim() || !unitId) {
      Alert.alert('Validation', 'Please enter a material name and select a unit.');
      return;
    }
    setSaving(true);
    try {
      const created = await materialsService.createMaterial({
        name_en: nameEn.trim(),
        name_ar: nameAr.trim() || undefined,
        unit_id: unitId,
        brand: brand.trim() || undefined,
        default_wastage_percent: wastage || '0',
      });
      navigation.replace('MaterialDetails', { materialId: created.id });
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Save failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('inventory.addMaterial')} />
      <AppCard style={styles.card}>
        <AppInput label="Name (EN)" value={nameEn} onChangeText={setNameEn} />
        <AppInput label="Name (AR)" value={nameAr} onChangeText={setNameAr} />
        <AppInput label="Brand" value={brand} onChangeText={setBrand} />
        <AppInput label="Default Wastage %" value={wastage} onChangeText={setWastage} keyboardType="decimal-pad" />
        <AppText variant="label" color="textSecondary">Unit of Measure</AppText>
        <View style={styles.chips}>
          {uoms.map(u => {
            const active = unitId === u.id;
            return (
              <Pressable key={u.id} onPress={() => setUnitId(u.id)} style={[styles.chip, active && styles.chipActive]}>
                <AppText variant="caption" color={active ? 'background' : 'textPrimary'}>{u.code}</AppText>
              </Pressable>
            );
          })}
        </View>
        <AppButton label={t('inventory.save')} loading={saving} fullWidth onPress={() => handleSave()} />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.sm },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: theme.spacing.xs },
  chip: { paddingHorizontal: theme.spacing.sm, paddingVertical: theme.spacing.xs, borderRadius: theme.radius.full, backgroundColor: theme.colors.secondarySurface, borderWidth: 1, borderColor: theme.colors.border },
  chipActive: { backgroundColor: theme.colors.primary, borderColor: theme.colors.primary },
});

export default MaterialFormScreen;
