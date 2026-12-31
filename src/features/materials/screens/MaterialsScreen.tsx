import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  EmptyState,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type MaterialDto } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const MaterialsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const [items, setItems] = useState<MaterialDto[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const res = await materialsService.listMaterials({
        page: 1,
        page_size: 50,
        search: search.trim() || undefined,
      });
      setItems(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load materials.');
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
      <AppHeader title={t('inventory.materialsTitle')} />
      <View style={styles.toolbar}>
        <AppInput
          placeholder={t('inventory.searchPlaceholder')}
          value={search}
          onChangeText={setSearch}
          onSubmitEditing={() => load(false)}
        />
        <View style={styles.row}>
          {hasPermission('materials.create') ? (
            <AppButton
              label={t('inventory.addMaterial')}
              size="sm"
              style={styles.flex}
              onPress={() => navigation.navigate('MaterialForm')}
            />
          ) : null}
          <AppButton
            label={t('inventory.suppliersTitle')}
            variant="secondary"
            size="sm"
            style={styles.flex}
            onPress={() => navigation.navigate('Suppliers')}
          />
        </View>
      </View>

      {loading ? (
        <LoadingIndicator />
      ) : error ? (
        <EmptyState
          title={t('inventory.materialsTitle')}
          message={error}
          actionLabel={t('inventory.retry')}
          onActionPress={() => load(false)}
        />
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={() => load(true)} tintColor={theme.colors.primary} />
          }
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('inventory.materialsTitle')} message={t('inventory.empty')} />}
          renderItem={({ item }) => (
            <Pressable onPress={() => navigation.navigate('MaterialDetails', { materialId: item.id })}>
              <AppCard style={styles.card}>
                <View style={styles.top}>
                  <AppText variant="caption" color="primary">{item.code}</AppText>
                  <AppText variant="caption" color="textMuted">{item.unit_code ?? '-'}</AppText>
                </View>
                <AppText variant="title" color="textPrimary">{item.name_en}</AppText>
                {item.name_ar ? <AppText variant="caption" color="textSecondary">{item.name_ar}</AppText> : null}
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
  row: { flexDirection: 'row', gap: theme.spacing.sm },
  flex: { flex: 1 },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  top: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default MaterialsScreen;
