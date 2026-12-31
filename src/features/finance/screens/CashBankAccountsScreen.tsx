import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import {
  financeService,
  type BankAccountDto,
  type BankTransactionDto,
  type CashAccountDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const CashBankAccountsScreen = () => {
  const { t, isRTL } = useTranslation();
  const [cash, setCash] = useState<CashAccountDto[]>([]);
  const [banks, setBanks] = useState<BankAccountDto[]>([]);
  const [txs, setTxs] = useState<BankTransactionDto[]>([]);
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
      const [c, b, tx] = await Promise.allSettled([
        financeService.listCashAccounts(),
        financeService.listBankAccounts(),
        financeService.listBankTransactions(),
      ]);
      if (c.status === 'fulfilled') setCash(c.value);
      if (b.status === 'fulfilled') setBanks(b.value);
      if (tx.status === 'fulfilled') setTxs(tx.value);
      const firstErr = [c, b, tx].find(r => r.status === 'rejected');
      if (firstErr && firstErr.status === 'rejected') {
        setError(firstErr.reason instanceof Error ? firstErr.reason.message : t('financeModule.loadError'));
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const handleReconcile = async (txId: string) => {
    try {
      setError(null);
      await financeService.reconcileBankTransaction(txId);
      load(true);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : t('financeModule.loadError'));
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.cashAndBank')} />
      {loading ? (
        <ActivityIndicator color={theme.colors.primary} style={styles.loader} />
      ) : (
        <ScrollView
          contentContainerStyle={styles.content}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={() => load(true)}
              tintColor={theme.colors.primary}
            />
          }
        >
          <Text style={styles.sectionTitle}>{t('financeModule.cashPosition')}</Text>
          {error ? <Text style={styles.emptyText}>{error}</Text> : null}
          {cash.length === 0 ? (
            <Text style={styles.emptyText}>{t('financeModule.empty')}</Text>
          ) : (
            cash.map((item) => (
              <View key={item.id} style={styles.card}>
                <Text style={styles.name}>{(isRTL && item.name_ar) || item.name_en}</Text>
                <Text style={styles.amount}>
                  {item.current_balance} {item.currency_code}
                </Text>
              </View>
            ))
          )}

          <Text style={styles.sectionTitle}>{t('financeModule.bankBalance')}</Text>
          {banks.length === 0 ? (
            <Text style={styles.emptyText}>{t('financeModule.empty')}</Text>
          ) : (
            banks.map((item) => (
              <View key={item.id} style={styles.card}>
                <View>
                  <Text style={styles.name}>{item.bank_name}</Text>
                  <Text style={styles.meta}>{item.account_name}</Text>
                </View>
                <Text style={styles.amount}>
                  {item.current_balance} {item.currency_code}
                </Text>
              </View>
            ))
          )}

          <Text style={styles.sectionTitle}>{t('financeModule.reconcile')}</Text>
          {txs.map((tx) => (
            <View key={tx.id} style={styles.card}>
              <View style={styles.txInfo}>
                <Text style={styles.name}>{tx.transaction_number} · {tx.tx_type}</Text>
                <Text style={styles.meta}>{tx.tx_date} · {tx.description}</Text>
              </View>
              <View style={styles.txRight}>
                <Text style={styles.amount}>{tx.amount} {tx.currency_code}</Text>
                {tx.is_reconciled ? (
                  <Text style={styles.reconciled}>{t('financeModule.reconciled')}</Text>
                ) : (
                  <TouchableOpacity onPress={() => handleReconcile(tx.id)}>
                    <Text style={styles.action}>{t('financeModule.reconcile')}</Text>
                  </TouchableOpacity>
                )}
              </View>
            </View>
          ))}
        </ScrollView>
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  loader: { marginTop: theme.spacing.xl },
  content: { padding: theme.spacing.md, gap: theme.spacing.sm },
  sectionTitle: {
    color: theme.colors.primary,
    fontSize: 14,
    fontWeight: '700',
    marginTop: theme.spacing.sm,
  },
  emptyText: { color: theme.colors.textMuted, fontSize: 13 },
  card: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  name: { color: theme.colors.textPrimary, fontSize: 14, fontWeight: '600' },
  meta: { color: theme.colors.textMuted, fontSize: 12 },
  amount: { color: theme.colors.primary, fontSize: 14, fontWeight: '700' },
  txInfo: { flex: 1, marginRight: theme.spacing.sm },
  txRight: { alignItems: 'flex-end', gap: 4 },
  reconciled: { color: theme.colors.textMuted, fontSize: 11 },
  action: { color: theme.colors.primary, fontSize: 12, fontWeight: '600' },
});

export default CashBankAccountsScreen;
