import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { AppHeader, EmptyState, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { financeService, type ExpenseDto } from '../../../services/api';
import { theme } from '../../../theme';

const ExpensesListScreen = () => {
  const { t } = useTranslation();
  const [items, setItems] = useState<ExpenseDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (isRefresh = false) => {
    try {
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      setItems(await financeService.listExpenses());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.expenses')} />
      {loading ? (
        <ActivityIndicator color={theme.colors.primary} style={styles.loader} />
      ) : (
        <FlatList
          data={items}
          keyExtractor={(item) => item.id}
          contentContainerStyle={styles.list}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={() => load(true)}
              tintColor={theme.colors.primary}
            />
          }
          ListEmptyComponent={
            <EmptyState icon="trending-down-outline" title={t('financeModule.expenses')} message={error ?? t('financeModule.empty')} />
          }
          renderItem={({ item }) => (
            <View style={styles.card}>
              <Text style={styles.desc}>{item.description}</Text>
              <View style={styles.row}>
                <Text style={styles.meta}>{item.reference_number ?? item.occurred_at.slice(0, 10)}</Text>
                <Text style={styles.amount}>
                  {item.amount} {item.currency_code}
                </Text>
              </View>
            </View>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  loader: { marginTop: theme.spacing.xl },
  list: { padding: theme.spacing.md, gap: theme.spacing.sm, flexGrow: 1 },
  card: {
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
    gap: 6,
  },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  desc: { color: theme.colors.textPrimary, fontSize: 14, fontWeight: '600' },
  meta: { color: theme.colors.textMuted, fontSize: 12 },
  amount: { color: theme.colors.primary, fontWeight: '700', fontSize: 14 },
});

export default ExpensesListScreen;
