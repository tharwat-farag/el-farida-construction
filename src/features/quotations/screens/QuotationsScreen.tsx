import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppInput, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type QuotationListItemDto } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const QuotationsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const [items, setItems] = useState<QuotationListItemDto[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true); else setLoading(true);
    try {
      const res = await quotationsService.list({ page: 1, page_size: 50, search: search.trim() || undefined });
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
      <AppHeader title={t('quotations.title')} />
      <View style={styles.toolbar}>
        <AppInput placeholder="Search..." value={search} onChangeText={setSearch} onSubmitEditing={() => load(false)} />
        <View style={styles.row}>
          {hasPermission('quotations.create') ? (
            <AppButton label={t('quotations.newQuotation')} size="sm" style={styles.flex} onPress={() => navigation.navigate('QuotationForm')} />
          ) : null}
          <AppButton label={t('quotations.contractsTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('Contracts')} />
        </View>
      </View>
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => load(true)} tintColor={theme.colors.primary} />}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('quotations.title')} message={t('quotations.empty')} />}
          renderItem={({ item }) => (
            <Pressable onPress={() => navigation.navigate('QuotationDetails', { quotationId: item.id })}>
              <AppCard style={styles.card}>
                <View style={styles.top}>
                  <AppText variant="caption" color="primary">{item.quotation_number} • Rev {item.current_revision_number}</AppText>
                  <AppText variant="caption" color="textMuted">{item.status.toUpperCase()}</AppText>
                </View>
                <AppText variant="title" color="textPrimary">{item.title ?? item.quotation_number}</AppText>
                <AppText variant="label" color="primary">{item.currency_code} {Number(item.total_amount).toLocaleString()}</AppText>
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

export default QuotationsScreen;
