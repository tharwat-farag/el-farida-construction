import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type SupplierPriceDto } from '../../../services/api';
import { theme } from '../../../theme';

const SupplierPricesScreen = () => {
  const route = useRoute<RouteProp<MainStackParamList, 'SupplierPrices'>>();
  const { t } = useTranslation();
  const [prices, setPrices] = useState<SupplierPriceDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setPrices(await materialsService.listSupplierPrices({
        material_id: route.params?.materialId,
        supplier_id: route.params?.supplierId,
      }));
    } catch {
      setPrices([]);
    } finally {
      setLoading(false);
    }
  }, [route.params?.materialId, route.params?.supplierId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('inventory.supplierPricesTitle')} />
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={prices}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('inventory.supplierPricesTitle')} message={t('inventory.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.top}>
                <AppText variant="label" color="textPrimary">{item.material_name_en ?? item.material_code ?? '-'}</AppText>
                <AppText variant="label" color="primary">{item.currency_code} {Number(item.unit_price).toLocaleString()}</AppText>
              </View>
              <AppText variant="caption" color="textSecondary">Supplier: {item.supplier_name ?? '-'}</AppText>
              <AppText variant="caption" color="textMuted">Effective: {item.effective_from.slice(0, 10)}</AppText>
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
  top: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default SupplierPricesScreen;
