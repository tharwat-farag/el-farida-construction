import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, StyleSheet, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppText,
  EmptyState,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import {
  ApiError,
  procurementService,
  type PurchaseOrderDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const PurchaseOrdersScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'PurchaseOrders'>) => {
  const { t } = useTranslation();
  const projectId = route.params?.projectId;
  const [items, setItems] = useState<PurchaseOrderDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(
        await procurementService.listPurchaseOrders(
          projectId ? { project_id: projectId } : undefined,
        ),
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('procurement.loadError'));
    } finally {
      setLoading(false);
    }
  }, [projectId, t]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader
        title={t('procurement.purchaseOrdersTitle')}
        showBack
        onBackPress={() => navigation.goBack()}
      />
      <View style={styles.actions}>
        <AppButton
          label={t('procurement.openGoodsReceipts')}
          size="sm"
          variant="secondary"
          onPress={() => navigation.navigate('GoodsReceipts')}
        />
      </View>
      {loading ? (
        <LoadingIndicator />
      ) : error ? (
        <AppCard style={styles.card}>
          <AppText variant="body" color="error">
            {error}
          </AppText>
          <AppButton
            label={t('common.retry')}
            size="sm"
            variant="secondary"
            onPress={load}
          />
        </AppCard>
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={
            <EmptyState
              title={t('procurement.purchaseOrdersTitle')}
              message={t('procurement.emptyPOs')}
            />
          }
          renderItem={({ item }) => (
            <Pressable
              onPress={() =>
                navigation.navigate('PurchaseOrderDetails', { poId: item.id })
              }
            >
              <AppCard style={styles.card}>
                <View style={styles.row}>
                  <AppText variant="caption" color="primary">
                    {item.po_number}
                  </AppText>
                  <AppText variant="caption" color="textMuted">
                    {item.status.toUpperCase()}
                  </AppText>
                </View>
                <AppText variant="title" color="textPrimary">
                  {item.currency_code} {Number(item.total_amount).toLocaleString()}
                </AppText>
                <AppText variant="caption" color="textSecondary">
                  {t('procurement.orderDate')}: {item.order_date}
                </AppText>
              </AppCard>
            </Pressable>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  actions: { marginBottom: theme.spacing.sm },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  row: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default PurchaseOrdersScreen;
