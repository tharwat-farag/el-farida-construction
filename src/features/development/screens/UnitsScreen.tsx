import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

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
import type { MainStackParamList } from '../../../navigation/types';
import { realEstateService, ApiError, type PropertyUnitDto } from '../../../services/api';
import { theme } from '../../../theme';

const UnitsScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const [items, setItems] = useState<PropertyUnitDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await realEstateService.listUnits());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('realEstate.loadError'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('realEstate.unitsTitle')} />
      <View style={styles.row}>
        <AppButton
          label={t('realEstate.availabilityTitle')}
          size="sm"
          variant="secondary"
          style={styles.flex}
          onPress={() => navigation.navigate('UnitAvailability')}
        />
        <AppButton
          label={t('realEstate.reservationsTitle')}
          size="sm"
          variant="secondary"
          style={styles.flex}
          onPress={() => navigation.navigate('Reservations')}
        />
      </View>
      <View style={styles.row}>
        <AppButton
          label={t('realEstate.salesTitle')}
          size="sm"
          variant="secondary"
          style={styles.flex}
          onPress={() => navigation.navigate('PropertySales')}
        />
        <AppButton
          label={t('realEstate.handoversTitle')}
          size="sm"
          variant="secondary"
          style={styles.flex}
          onPress={() => navigation.navigate('Handovers')}
        />
      </View>
      <View style={styles.row}>
        <AppButton
          label={`+ ${t('realEstate.newUnit')}`}
          size="sm"
          style={styles.flex}
          onPress={() => navigation.navigate('UnitForm')}
        />
        <AppButton
          label={`+ ${t('realEstate.newReservation')}`}
          size="sm"
          variant="secondary"
          style={styles.flex}
          onPress={() => navigation.navigate('ReservationForm')}
        />
      </View>
      {loading ? (
        <LoadingIndicator />
      ) : error ? (
        <AppCard style={styles.card}>
          <AppText variant="body" color="error">{error}</AppText>
          <AppButton label={t('common.retry')} size="sm" variant="secondary" onPress={load} />
        </AppCard>
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={
            <EmptyState
              title={t('realEstate.unitsTitle')}
              message={t('realEstate.empty')}
            />
          }
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.top}>
                <AppText variant="caption" color="primary">
                  {item.unit_code}
                </AppText>
                <AppText variant="caption" color="textMuted">
                  {item.status.toUpperCase()}
                </AppText>
              </View>
              <AppText variant="title" color="textPrimary">
                {item.currency_code} {Number(item.list_price).toLocaleString()}
              </AppText>
              <AppText variant="caption" color="textSecondary">
                {Number(item.area_sqm)} m² • {Number(item.price_per_sqm).toLocaleString()}/m²
              </AppText>
            </AppCard>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: theme.spacing.xs, marginBottom: theme.spacing.xs },
  flex: { flex: 1 },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl, marginTop: theme.spacing.xs },
  card: { gap: 4 },
  top: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default UnitsScreen;
