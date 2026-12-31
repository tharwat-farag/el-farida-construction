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
  type GoodsReceiptDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const GoodsReceiptsScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'GoodsReceipts'>) => {
  const { t } = useTranslation();
  const poId = route.params?.poId;
  const [items, setItems] = useState<GoodsReceiptDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(
        await procurementService.listGoodsReceipts(poId ? { po_id: poId } : undefined),
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('procurement.loadError'));
    } finally {
      setLoading(false);
    }
  }, [poId, t]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader
        title={t('procurement.goodsReceiptsTitle')}
        showBack
        onBackPress={() => navigation.goBack()}
      />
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
              title={t('procurement.goodsReceiptsTitle')}
              message={t('procurement.emptyGRNs')}
            />
          }
          renderItem={({ item }) => (
            <Pressable
              onPress={() =>
                navigation.navigate('PurchaseOrderDetails', { poId: item.po_id })
              }
            >
              <AppCard style={styles.card}>
                <View style={styles.row}>
                  <AppText variant="caption" color="primary">
                    {item.grn_number}
                  </AppText>
                  <AppText variant="caption" color="textMuted">
                    {item.receipt_date}
                  </AppText>
                </View>
                <AppText variant="caption" color="textSecondary">
                  {t('procurement.poLinesSection')}: {item.lines.length}
                </AppText>
                {item.notes ? (
                  <AppText variant="body" color="textPrimary">
                    {item.notes}
                  </AppText>
                ) : null}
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
  row: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default GoodsReceiptsScreen;
