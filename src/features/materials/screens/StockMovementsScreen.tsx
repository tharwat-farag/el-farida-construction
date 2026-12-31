import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type StockMovementDto } from '../../../services/api';
import { theme } from '../../../theme';

const StockMovementsScreen = () => {
  const route = useRoute<RouteProp<MainStackParamList, 'StockMovements'>>();
  const { t } = useTranslation();
  const [movements, setMovements] = useState<StockMovementDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setMovements(await materialsService.listMovements({
        warehouse_id: route.params?.warehouseId,
        material_id: route.params?.materialId,
      }));
    } catch {
      setMovements([]);
    } finally {
      setLoading(false);
    }
  }, [route.params?.warehouseId, route.params?.materialId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('inventory.movementsTitle')} />
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={movements}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('inventory.movementsTitle')} message={t('inventory.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.row}>
                <AppText variant="caption" color="primary">{item.movement_number} • {item.movement_type.toUpperCase()}</AppText>
                <AppText variant="caption" color="textPrimary">{Number(item.quantity).toLocaleString()}</AppText>
              </View>
              <AppText variant="caption" color="textSecondary">
                {item.material_code ?? '-'} @ {item.warehouse_code ?? '-'}
              </AppText>
              <AppText variant="caption" color="textMuted">
                {item.currency_code} {Number(item.total_cost).toLocaleString()}
              </AppText>
            </AppCard>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  row: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default StockMovementsScreen;
