import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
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
  realEstateService,
  type UnitReservationDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const ReservationsScreen = ({
  navigation,
}: MainStackScreenProps<'Reservations'>) => {
  const { t } = useTranslation();
  const [items, setItems] = useState<UnitReservationDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await realEstateService.listReservations());
    } catch (err) {
      setItems([]);
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const handleCancel = async (id: string) => {
    setBusyId(id);
    setError(null);
    try {
      await realEstateService.cancelReservation(id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader
        title={t('realEstate.reservationsTitle')}
        onBackPress={() => navigation.goBack()}
      />
      <View style={styles.toolbar}>
        <AppButton
          label={t('realEstate.newReservation')}
          size="sm"
          icon="add-outline"
          onPress={() => navigation.navigate('ReservationForm')}
        />
      </View>
      {error ? (
        <AppCard variant="secondary" style={styles.errorCard}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}
      {loading ? (
        <LoadingIndicator />
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={
            <EmptyState
              title={t('realEstate.reservationsTitle')}
              message={t('realEstate.empty')}
            />
          }
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.top}>
                <AppText variant="caption" color="primary">
                  {item.currency_code} {Number(item.reservation_amount).toLocaleString()}
                </AppText>
                <AppText variant="caption" color="textMuted">
                  {item.status.toUpperCase()}
                </AppText>
              </View>
              <AppText variant="caption" color="textSecondary">
                {item.reserved_at.slice(0, 10)}
              </AppText>
              {item.status === 'active' || item.status === 'reserved' ? (
                <View style={styles.actions}>
                  <AppButton
                    label={t('realEstate.convertToSale')}
                    size="sm"
                    variant="secondary"
                    disabled={busyId === item.id}
                    onPress={() =>
                      navigation.navigate('ConvertReservationToSale', {
                        reservationId: item.id,
                        unitId: item.unit_id,
                        customerId: item.customer_id,
                        currencyCode: item.currency_code,
                        reservationAmount: item.reservation_amount,
                      })
                    }
                  />
                  <AppButton
                    label={t('realEstate.cancelReservation')}
                    size="sm"
                    variant="outline"
                    loading={busyId === item.id}
                    onPress={() => handleCancel(item.id)}
                  />
                </View>
              ) : null}
            </AppCard>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  toolbar: { paddingHorizontal: theme.spacing.md, paddingBottom: theme.spacing.sm },
  errorCard: { marginHorizontal: theme.spacing.md, marginBottom: theme.spacing.sm },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  top: { flexDirection: 'row', justifyContent: 'space-between' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: theme.spacing.xs, marginTop: theme.spacing.xs },
});

export default ReservationsScreen;
