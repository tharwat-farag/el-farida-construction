import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

import { AppHeader, EmptyState, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { financeService, type JournalEntryDto } from '../../../services/api';
import { theme } from '../../../theme';

const JournalEntriesScreen = () => {
  const { t } = useTranslation();
  const [items, setItems] = useState<JournalEntryDto[]>([]);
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
      setItems(await financeService.listJournals());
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

  const handlePost = (je: JournalEntryDto) => {
    Alert.alert(t('financeModule.post'), je.journal_number, [
      { text: 'Cancel', style: 'cancel' },
      {
        text: t('financeModule.post'),
        onPress: async () => {
          try {
            await financeService.postJournal(je.id);
            load(true);
          } catch (e: unknown) {
            Alert.alert(t('financeModule.post'), e instanceof Error ? e.message : t('financeModule.loadError'));
          }
        },
      },
    ]);
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.journals')} />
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
            <EmptyState icon="book-outline" title={t('financeModule.journals')} message={error ?? t('financeModule.empty')} />
          }
          renderItem={({ item }) => (
            <View style={styles.card}>
              <View style={styles.headerRow}>
                <Text style={styles.num}>{item.journal_number}</Text>
                <Text style={styles.status}>{item.status}</Text>
              </View>
              <Text style={styles.desc}>{item.description}</Text>
              <View style={styles.footerRow}>
                <Text style={styles.meta}>
                  {item.journal_date} · {item.total_debit} {item.currency_code}
                </Text>
                {item.status === 'draft' && (
                  <TouchableOpacity style={styles.postBtn} onPress={() => handlePost(item)}>
                    <Text style={styles.postBtnText}>{t('financeModule.post')}</Text>
                  </TouchableOpacity>
                )}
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
  headerRow: { flexDirection: 'row', justifyContent: 'space-between' },
  num: { color: theme.colors.primary, fontWeight: '700' },
  status: { color: theme.colors.textSecondary, fontSize: 12, textTransform: 'uppercase' },
  desc: { color: theme.colors.textPrimary, fontSize: 14 },
  footerRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  meta: { color: theme.colors.textMuted, fontSize: 12 },
  postBtn: {
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.sm,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: 6,
  },
  postBtnText: { color: theme.colors.background, fontWeight: '700', fontSize: 12 },
});

export default JournalEntriesScreen;
