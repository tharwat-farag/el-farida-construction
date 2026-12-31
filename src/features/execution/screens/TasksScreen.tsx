import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { ApiError, siteExecutionService, type ExecutionTaskDto } from '../../../services/api';
import { theme } from '../../../theme';

const TasksScreen = () => {
  const { t } = useTranslation();
  const [items, setItems] = useState<ExecutionTaskDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await siteExecutionService.listTasks());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('execution.tasksTitle')} />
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
          ListEmptyComponent={<EmptyState title={t('execution.tasksTitle')} message={t('execution.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <View style={styles.row}>
                <AppText variant="caption" color="primary">{item.code}</AppText>
                <AppText variant="caption" color="textMuted">{Number(item.progress_percent)}%</AppText>
              </View>
              <AppText variant="title" color="textPrimary">{item.title_en}</AppText>
              <AppText variant="caption" color="textSecondary">{item.status.toUpperCase()} • {item.priority.toUpperCase()}</AppText>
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

export default TasksScreen;
