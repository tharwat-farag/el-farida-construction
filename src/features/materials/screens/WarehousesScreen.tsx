import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { ApiError, materialsService, type WarehouseDto } from '../../../services/api';
import { theme } from '../../../theme';

const WarehousesScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const [warehouses, setWarehouses] = useState<WarehouseDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setWarehouses(await materialsService.listWarehouses());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('inventory.warehousesTitle')} />
      <View style={styles.actions}>
        <AppButton label={t('inventory.inventoryTitle')} size="sm" variant="secondary" onPress={() => navigation.navigate('InventoryOverview')} />
      </View>
      {loading ? <LoadingIndicator /> : error ? (
        <AppCard style={styles.card}>
          <AppText variant="body" color="error">{error}</AppText>
          <AppButton label={t('common.retry')} size="sm" variant="secondary" onPress={load} />
        </AppCard>
      ) : (
        <FlatList
          data={warehouses}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('inventory.warehousesTitle')} message={t('inventory.empty')} />}
          renderItem={({ item }) => (
            <Pressable onPress={() => navigation.navigate('WarehouseDetails', { warehouseId: item.id })}>
              <AppCard style={styles.card}>
                <AppText variant="caption" color="primary">{item.code}</AppText>
                <AppText variant="title" color="textPrimary">{item.name_en}</AppText>
                {item.location ? <AppText variant="caption" color="textSecondary">{item.location}</AppText> : null}
              </AppCard>
            </Pressable>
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
});

export default WarehousesScreen;
