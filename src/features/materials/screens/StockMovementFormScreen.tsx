import React, { useEffect, useState } from 'react';
import { Alert, StyleSheet } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, ScreenContainer } from '../../../components';
import SearchablePicker, { type PickerOption } from '../../finance/components/SearchablePicker';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const StockMovementFormScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t, isRTL } = useTranslation();
  const currency = useAppStore(state => state.currency);

  const [warehouses, setWarehouses] = useState<PickerOption[]>([]);
  const [materials, setMaterials] = useState<PickerOption[]>([]);
  const [warehouseId, setWarehouseId] = useState<string | null>(null);
  const [materialId, setMaterialId] = useState<string | null>(null);
  const [quantity, setQuantity] = useState('');
  const [unitCost, setUnitCost] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    materialsService
      .listWarehouses()
      .then(rows =>
        setWarehouses(
          rows.map(w => ({
            id: w.id,
            label: `${w.code} — ${(isRTL && w.name_ar) || w.name_en}`,
            subtitle: w.location ?? undefined,
          })),
        ),
      )
      .catch(() => {});
    materialsService
      .listMaterials({ page: 1, page_size: 100 })
      .then(res =>
        setMaterials(
          res.items.map(m => ({
            id: m.id,
            label: `${m.code} — ${(isRTL && m.name_ar) || m.name_en}`,
          })),
        ),
      )
      .catch(() => {});
  }, [isRTL]);

  const handleSave = async () => {
    if (!warehouseId || !materialId || !quantity.trim() || !unitCost.trim()) {
      Alert.alert('Validation', 'Please select warehouse and material, and enter quantity and unit cost.');
      return;
    }
    setSaving(true);
    try {
      await materialsService.receiveStock({
        warehouse_id: warehouseId,
        material_id: materialId,
        quantity: quantity.trim(),
        unit_cost: unitCost.trim(),
        currency_code: currency,
        idempotency_key: `rec-${Date.now()}`,
      });
      navigation.goBack();
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Stock receipt failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('inventory.newMovement')} subtitle={t('inventory.receipt')} />
      <AppCard style={styles.card}>
        <SearchablePicker
          label="Warehouse"
          placeholder="Select warehouse"
          options={warehouses}
          selectedId={warehouseId}
          onSelect={o => setWarehouseId(o.id)}
        />
        <SearchablePicker
          label="Material"
          placeholder="Select material"
          options={materials}
          selectedId={materialId}
          onSelect={o => setMaterialId(o.id)}
        />
        <AppInput label="Quantity" value={quantity} onChangeText={setQuantity} keyboardType="decimal-pad" />
        <AppInput label="Unit Cost" value={unitCost} onChangeText={setUnitCost} keyboardType="decimal-pad" />
        <AppButton label={t('inventory.save')} loading={saving} fullWidth onPress={() => handleSave()} />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.sm },
});

export default StockMovementFormScreen;
