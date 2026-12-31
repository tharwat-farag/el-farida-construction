import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type InventorySummaryDto } from '../../../services/api';
import { theme } from '../../../theme';

const InventoryOverviewScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const [summary, setSummary] = useState<InventorySummaryDto | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setSummary(await materialsService.getInventorySummary());
    } catch {
      setSummary(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('inventory.inventoryTitle')} />
      {loading ? <LoadingIndicator /> : (
        <View style={styles.grid}>
          <AppCard style={styles.kpi}>
            <AppText variant="caption" color="textMuted">{t('inventory.totalMaterials')}</AppText>
            <AppText variant="title" color="primary">{summary?.total_materials_in_stock ?? 0}</AppText>
          </AppCard>
          <AppCard style={styles.kpi}>
            <AppText variant="caption" color="textMuted">{t('inventory.totalWarehouses')}</AppText>
            <AppText variant="title" color="textPrimary">{summary?.total_warehouses ?? 0}</AppText>
          </AppCard>
          <AppCard style={styles.kpi}>
            <AppText variant="caption" color="textMuted">{t('inventory.lowStock')}</AppText>
            <AppText variant="title" color="warning">{summary?.low_stock_items_count ?? 0}</AppText>
          </AppCard>
        </View>
      )}
      <View style={styles.actions}>
        <AppButton label={t('inventory.materialsTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('Materials')} />
        <AppButton label={t('inventory.warehousesTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('Warehouses')} />
        <AppButton label={t('inventory.inventoryTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('InventoryDetails', {})} />
        <AppButton label={t('inventory.movementsTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('StockMovements')} />
        <AppButton label={t('inventory.newMovement')} size="sm" onPress={() => navigation.navigate('StockMovementForm', { mode: 'receipt' })} />
      </View>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  grid: { gap: theme.spacing.sm, marginBottom: theme.spacing.md },
  kpi: { gap: 4 },
  actions: { gap: theme.spacing.sm },
});

export default InventoryOverviewScreen;
