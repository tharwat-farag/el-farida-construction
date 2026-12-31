import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
  AppCard,
  AppHeader,
  AppText,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import {
  realEstateService,
  type AvailabilitySummaryDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const UnitAvailabilityScreen = () => {
  const { t } = useTranslation();
  const [summary, setSummary] = useState<AvailabilitySummaryDto | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setSummary(await realEstateService.getAvailability());
    } catch {
      setSummary(null);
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
    <ScreenContainer scrollable>
      <AppHeader title={t('realEstate.availabilityTitle')} />
      {loading ? (
        <LoadingIndicator />
      ) : (
        <View style={styles.grid}>
          <AppCard style={styles.card}>
            <AppText variant="caption" color="textMuted">
              {t('realEstate.totalUnits')}
            </AppText>
            <AppText variant="title" color="textPrimary">
              {summary?.total_units ?? 0}
            </AppText>
          </AppCard>
          <AppCard style={styles.card}>
            <AppText variant="caption" color="textMuted">
              {t('realEstate.available')}
            </AppText>
            <AppText variant="title" color="primary">
              {summary?.available_units ?? 0}
            </AppText>
          </AppCard>
          <AppCard style={styles.card}>
            <AppText variant="caption" color="textMuted">
              {t('realEstate.reserved')}
            </AppText>
            <AppText variant="title" color="warning">
              {summary?.reserved_units ?? 0}
            </AppText>
          </AppCard>
          <AppCard style={styles.card}>
            <AppText variant="caption" color="textMuted">
              {t('realEstate.sold')}
            </AppText>
            <AppText variant="title" color="textSecondary">
              {summary?.sold_units ?? 0}
            </AppText>
          </AppCard>
        </View>
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  grid: { gap: theme.spacing.sm },
  card: { gap: 4 },
});

export default UnitAvailabilityScreen;
