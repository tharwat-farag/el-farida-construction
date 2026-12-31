import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

import { AppHeader, EmptyState, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { financeService, type AccountDto } from '../../../services/api';
import { theme } from '../../../theme';

const ChartOfAccountsScreen = () => {
  const { t, isRTL } = useTranslation();
  const [items, setItems] = useState<AccountDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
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
      setItems(await financeService.listAccounts());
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

  const handleSeed = async () => {
    setSeeding(true);
    try {
      setError(null);
      const seeded = await financeService.seedAccounts();
      setItems(seeded);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setSeeding(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.chartOfAccounts')} />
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
            <View style={styles.emptyWrap}>
              <EmptyState icon="list-outline" title={t('financeModule.chartOfAccounts')} message={error ?? t('financeModule.empty')} />
              {!error ? (
                <TouchableOpacity style={styles.seedBtn} onPress={handleSeed} disabled={seeding}>
                  <Text style={styles.seedBtnText}>{t('financeModule.seedAccounts')}</Text>
                </TouchableOpacity>
              ) : null}
            </View>
          }
          renderItem={({ item }) => (
            <View style={styles.card}>
              <Text style={styles.code}>{item.code}</Text>
              <View style={styles.info}>
                <Text style={styles.name}>{(isRTL && item.name_ar) || item.name_en}</Text>
                <Text style={styles.meta}>
                  {item.category} · {item.normal_balance}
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
  emptyWrap: { alignItems: 'center', gap: theme.spacing.md, marginTop: theme.spacing.xl },
  seedBtn: {
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.lg,
    paddingVertical: theme.spacing.sm,
  },
  seedBtnText: { color: theme.colors.background, fontWeight: '700' },
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.md,
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  code: { color: theme.colors.primary, fontWeight: '700', minWidth: 56 },
  info: { flex: 1 },
  name: { color: theme.colors.textPrimary, fontSize: 15, fontWeight: '600' },
  meta: { color: theme.colors.textMuted, fontSize: 12, marginTop: 2 },
});

export default ChartOfAccountsScreen;
