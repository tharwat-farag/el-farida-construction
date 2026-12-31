import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type ContractDto } from '../../../services/api';
import { theme } from '../../../theme';

const ContractsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const [items, setItems] = useState<ContractDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true); else setLoading(true);
    try {
      const res = await quotationsService.listContracts({ page: 1, page_size: 50 });
      setItems(res.items);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useFocusEffect(useCallback(() => {
    load(false);
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('quotations.contractsTitle')} />
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => load(true)} tintColor={theme.colors.primary} />}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('quotations.contractsTitle')} message={t('quotations.empty')} />}
          renderItem={({ item }) => (
            <Pressable onPress={() => navigation.navigate('ContractDetails', { contractId: item.id })}>
              <AppCard style={styles.card}>
                <View style={styles.top}>
                  <AppText variant="caption" color="primary">{item.contract_number}</AppText>
                  <AppText variant="caption" color="textMuted">{item.status.toUpperCase()}</AppText>
                </View>
                <AppText variant="title" color="textPrimary">{item.title}</AppText>
                <AppText variant="label" color="primary">{item.currency_code} {Number(item.contract_value).toLocaleString()}</AppText>
              </AppCard>
            </Pressable>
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

export default ContractsScreen;
