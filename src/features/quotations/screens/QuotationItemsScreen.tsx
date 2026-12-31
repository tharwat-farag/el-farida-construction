import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type QuotationItemDto } from '../../../services/api';
import { theme } from '../../../theme';

const QuotationItemsScreen = () => {
  const route = useRoute<RouteProp<MainStackParamList, 'QuotationItems'>>();
  const { t } = useTranslation();
  const [items, setItems] = useState<QuotationItemDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qt = await quotationsService.getById(route.params.quotationId);
      setItems(qt.items);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [route.params.quotationId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('quotations.itemsTitle')} />
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('quotations.itemsTitle')} message={t('quotations.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <AppText variant="label" color="textPrimary">{item.description}</AppText>
              <View style={styles.row}>
                <AppText variant="caption" color="textSecondary">{Number(item.quantity)} {item.unit_label ?? ''} × {Number(item.unit_price).toLocaleString()}</AppText>
                <AppText variant="caption" color="primary">{Number(item.line_total).toLocaleString()}</AppText>
              </View>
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

export default QuotationItemsScreen;
