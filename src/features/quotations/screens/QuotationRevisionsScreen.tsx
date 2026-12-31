import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type QuotationRevisionSummaryDto } from '../../../services/api';
import { theme } from '../../../theme';

const QuotationRevisionsScreen = () => {
  const route = useRoute<RouteProp<MainStackParamList, 'QuotationRevisions'>>();
  const { t } = useTranslation();
  const [revs, setRevs] = useState<QuotationRevisionSummaryDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRevs(await quotationsService.listRevisions(route.params.quotationId));
    } catch {
      setRevs([]);
    } finally {
      setLoading(false);
    }
  }, [route.params.quotationId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('quotations.revisionsTitle')} />
      {loading ? <LoadingIndicator /> : (
        <FlatList
          data={revs}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('quotations.revisionsTitle')} message={t('quotations.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.row}>
                <AppText variant="label" color="primary">Rev {item.revision_number}</AppText>
                <AppText variant="caption" color="textMuted">{item.status.toUpperCase()}</AppText>
              </View>
              <AppText variant="body" color="textPrimary">{item.currency_code} {Number(item.total_amount).toLocaleString()}</AppText>
              {item.revision_reason ? <AppText variant="caption" color="textSecondary">{item.revision_reason}</AppText> : null}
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

export default QuotationRevisionsScreen;
