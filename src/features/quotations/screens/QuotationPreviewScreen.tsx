import React, { useCallback, useState } from 'react';
import { StyleSheet } from 'react-native';
import { useFocusEffect, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';

import { AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { quotationsService, type QuotationDetailDto } from '../../../services/api';
import { theme } from '../../../theme';

const QuotationPreviewScreen = () => {
  const route = useRoute<RouteProp<MainStackParamList, 'QuotationPreview'>>();
  const { t } = useTranslation();
  const [qt, setQt] = useState<QuotationDetailDto | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setQt(await quotationsService.getById(route.params.quotationId));
    } catch {
      setQt(null);
    } finally {
      setLoading(false);
    }
  }, [route.params.quotationId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  if (loading) return <ScreenContainer><LoadingIndicator /></ScreenContainer>;
  if (!qt) return <ScreenContainer><EmptyState title={t('quotations.previewTitle')} message={t('quotations.empty')} /></ScreenContainer>;

  const rev = qt.current_revision;
  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('quotations.previewTitle')} subtitle={`${qt.quotation_number} • Rev ${rev.revision_number}`} />
      <AppCard style={styles.card}>
        <AppText variant="title" color="textPrimary">{qt.title ?? qt.quotation_number}</AppText>
        <AppText variant="caption" color="textSecondary">Customer: {qt.customer_name ?? '-'}</AppText>
        <AppText variant="caption" color="textSecondary">Items: {qt.items.length}</AppText>
        <AppText variant="title" color="primary">{rev.currency_code} {Number(rev.total_amount).toLocaleString()}</AppText>
        <AppText variant="caption" color="textMuted">English PDF export available at GET /api/v1/quotations/{qt.id}/pdf?lang=en</AppText>
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.xs },
});

export default QuotationPreviewScreen;
