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
import { financeService, type FiscalYearDto } from '../../../services/api';
import { theme } from '../../../theme';

const AccountingPeriodsScreen = () => {
  const { t, isRTL } = useTranslation();
  const [items, setItems] = useState<FiscalYearDto[]>([]);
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
      setItems(await financeService.listFiscalYears());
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

  const handleClose = async (periodId: string) => {
    try {
      await financeService.closePeriod(periodId);
      load(true);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : t('financeModule.loadError'));
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.periods')} />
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
            <EmptyState icon="calendar-outline" title={t('financeModule.periods')} message={error ?? t('financeModule.empty')} />
          }
          renderItem={({ item }) => (
            <View style={styles.card}>
              <Text style={styles.title}>
                {item.code} — {(isRTL && item.name_ar) || item.name_en}
              </Text>
              <Text style={styles.meta}>
                {item.start_date} → {item.end_date} ({item.status})
              </Text>
              {item.periods.map((p) => (
                <View key={p.id} style={styles.periodRow}>
                  <Text style={styles.periodName}>
                    {p.name} ({p.status})
                  </Text>
                  {p.status === 'open' && (
                    <TouchableOpacity style={styles.closeBtn} onPress={() => handleClose(p.id)}>
                      <Text style={styles.closeBtnText}>{t('financeModule.closePeriod')}</Text>
                    </TouchableOpacity>
                  )}
                </View>
              ))}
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
    gap: 8,
  },
  title: { color: theme.colors.textPrimary, fontSize: 15, fontWeight: '700' },
  meta: { color: theme.colors.textMuted, fontSize: 12 },
  periodRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingTop: 6,
    borderTopWidth: 1,
    borderTopColor: theme.colors.border,
  },
  periodName: { color: theme.colors.textSecondary, fontSize: 13 },
  closeBtn: {
    borderWidth: 1,
    borderColor: theme.colors.primary,
    borderRadius: theme.radius.sm,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 4,
  },
  closeBtnText: { color: theme.colors.primary, fontSize: 12, fontWeight: '600' },
});

export default AccountingPeriodsScreen;
