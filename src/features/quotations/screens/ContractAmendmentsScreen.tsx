import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type ContractAmendmentDto } from '../../../services/api';
import { theme } from '../../../theme';

const ContractAmendmentsScreen = () => {
  const route = useRoute<RouteProp<MainStackParamList, 'ContractAmendments'>>();
  const { t } = useTranslation();
  const [items, setItems] = useState<ContractAmendmentDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await quotationsService.listAmendments(route.params.contractId));
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [route.params.contractId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('quotations.amendmentsTitle')} />
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('quotations.amendmentsTitle')} message={t('quotations.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.row}>
                <AppText variant="label" color="primary">Amendment #{item.amendment_number}</AppText>
                <AppText variant="caption" color="textPrimary">Δ {Number(item.value_delta).toLocaleString()}</AppText>
              </View>
              <AppText variant="caption" color="textSecondary">{item.reason}</AppText>
              <AppText variant="caption" color="textMuted">New Value: {Number(item.new_contract_value).toLocaleString()}</AppText>
            </AppCard>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  row: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default ContractAmendmentsScreen;
