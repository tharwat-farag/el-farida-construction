import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type SupplierDto } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const SuppliersScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const [items, setItems] = useState<SupplierDto[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true); else setLoading(true);
    try {
      const res = await materialsService.listSuppliers({ page: 1, page_size: 50, search: search.trim() || undefined });
      setItems(res.items);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [search]);

  useFocusEffect(useCallback(() => {
    load(false);
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('inventory.suppliersTitle')} />
      <View style={styles.toolbar}>
        <AppInput placeholder={t('inventory.searchPlaceholder')} value={search} onChangeText={setSearch} onSubmitEditing={() => load(false)} />
        {hasPermission('suppliers.create') ? (
          <AppButton label={t('inventory.addSupplier')} size="sm" onPress={() => navigation.navigate('SupplierForm')} />
        ) : null}
      </View>
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => load(true)} tintColor={theme.colors.primary} />}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('inventory.suppliersTitle')} message={t('inventory.empty')} />}
          renderItem={({ item }) => (
            <Pressable onPress={() => navigation.navigate('SupplierDetails', { supplierId: item.id })}>
              <AppCard style={styles.card}>
                <AppText variant="caption" color="primary">{item.code}</AppText>
                <AppText variant="title" color="textPrimary">{item.name}</AppText>
                {item.phone ? <AppText variant="caption" color="textSecondary">{item.phone}</AppText> : null}
              </AppCard>
            </Pressable>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  toolbar: { gap: theme.spacing.sm, marginBottom: theme.spacing.sm },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
});

export default SuppliersScreen;
