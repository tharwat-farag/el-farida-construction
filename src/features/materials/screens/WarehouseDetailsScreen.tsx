import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type InventoryBalanceDto } from '../../../services/api';
import { theme } from '../../../theme';

const WarehouseDetailsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'WarehouseDetails'>>();
  const { warehouseId } = route.params;
  const { t } = useTranslation();

  const [balances, setBalances] = useState<InventoryBalanceDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setBalances(await materialsService.listBalances({ warehouse_id: warehouseId }));
    } catch {
      setBalances([]);
    } finally {
      setLoading(false);
    }
  }, [warehouseId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('inventory.warehousesTitle')} />
      <View style={styles.actions}>
        <AppButton
          label={t('inventory.movementsTitle')}
          size="sm"
          variant="secondary"
          onPress={() => navigation.navigate('StockMovements', { warehouseId })}
        />
      </View>
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={balances}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('inventory.inventoryTitle')} message={t('inventory.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <AppText variant="label" color="textPrimary">{item.material_name_en ?? item.material_code ?? '-'}</AppText>
              <View style={styles.row}>
                <AppText variant="caption" color="textSecondary">Qty: {Number(item.quantity).toLocaleString()}</AppText>
                <AppText variant="caption" color="primary">{item.currency_code} {Number(item.stock_value).toLocaleString()}</AppText>
              </View>
            </AppCard>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  actions: { marginBottom: theme.spacing.sm },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  row: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default WarehouseDetailsScreen;
