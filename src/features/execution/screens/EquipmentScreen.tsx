import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { ApiError, siteExecutionService, type EquipmentDto } from '../../../services/api';
import { theme } from '../../../theme';

const EquipmentScreen = () => {
  const { t } = useTranslation();
  const [items, setItems] = useState<EquipmentDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await siteExecutionService.listEquipment());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('execution.equipmentTitle')} />
      {loading ? <LoadingIndicator /> : error ? (
        <AppCard style={styles.card}>
          <AppText variant="body" color="error">{error}</AppText>
          <AppButton label={t('common.retry')} size="sm" variant="secondary" onPress={load} />
        </AppCard>
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={<EmptyState title={t('execution.equipmentTitle')} message={t('execution.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <AppText variant="caption" color="primary">{item.code} • {item.ownership_type}</AppText>
              <AppText variant="title" color="textPrimary">{item.name}</AppText>
              <AppText variant="caption" color="textSecondary">{item.category} • {item.status.toUpperCase()}</AppText>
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
});

export default EquipmentScreen;
