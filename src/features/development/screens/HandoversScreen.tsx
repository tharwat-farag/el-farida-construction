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
  type UnitHandoverDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const HandoversScreen = ({ navigation }: MainStackScreenProps<'Handovers'>) => {
  const { t } = useTranslation();
  const [items, setItems] = useState<UnitHandoverDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await realEstateService.listHandovers());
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

  const handleComplete = async (id: string) => {
    setBusyId(id);
    setError(null);
    try {
      await realEstateService.completeHandover(id);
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
        title={t('realEstate.handoversTitle')}
        onBackPress={() => navigation.goBack()}
      />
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
              title={t('realEstate.handoversTitle')}
              message={t('realEstate.empty')}
            />
          }
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.top}>
                <AppText variant="caption" color="primary">
                  {item.handover_number}
                </AppText>
                <AppText variant="caption" color="textMuted">
                  {item.status.toUpperCase()}
                </AppText>
              </View>
              <AppText variant="caption" color="textSecondary">
                {t('realEstate.plannedDate')}: {item.planned_handover_date ?? '-'}
              </AppText>
              {item.status !== 'completed' && item.status !== 'handed_over' ? (
                <AppButton
                  label={t('realEstate.completeHandover')}
                  size="sm"
                  variant="secondary"
                  loading={busyId === item.id}
                  onPress={() => handleComplete(item.id)}
                />
              ) : null}
            </AppCard>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  errorCard: { marginHorizontal: theme.spacing.md, marginBottom: theme.spacing.sm },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: 4 },
  top: { flexDirection: 'row', justifyContent: 'space-between' },
});

export default HandoversScreen;
