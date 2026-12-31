import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
  AppCard,
  AppHeader,
  AppText,
  EmptyState,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import { realEstateService, type PropertySaleDto } from '../../../services/api';
import { theme } from '../../../theme';

const PropertySalesScreen = () => {
  const { t } = useTranslation();
  const [items, setItems] = useState<PropertySaleDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await realEstateService.listSales());
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('realEstate.salesTitle')} />
      {loading ? (
        <LoadingIndicator />
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={
            <EmptyState
              title={t('realEstate.salesTitle')}
              message={t('realEstate.empty')}
            />
          }
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.top}>
                <AppText variant="caption" color="primary">
                  {item.contract_number}
                </AppText>
                <AppText variant="caption" color="textMuted">
                  {item.status.toUpperCase()}
                </AppText>
              </View>
              <AppText variant="title" color="textPrimary">
                {item.currency_code} {Number(item.amount).toLocaleString()}
              </AppText>
              <AppText variant="caption" color="textSecondary">
                {item.sale_date}
              </AppText>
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
  top: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default PropertySalesScreen;
