import React, { useCallback, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { ApiError, siteExecutionService, type SiteDto } from '../../../services/api';
import { theme } from '../../../theme';

const SitesScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const [items, setItems] = useState<SiteDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await siteExecutionService.listSites());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('execution.sitesTitle')} />
      <View style={styles.navRow}>
        <AppButton label={t('execution.tasksTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('Tasks')} />
        <AppButton label={t('execution.dailyReportsTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('DailyReports')} />
      </View>
      <View style={styles.navRow}>
        <AppButton label={t('execution.workforceTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('Workforce')} />
        <AppButton label={t('execution.equipmentTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('Equipment')} />
      </View>
      <View style={styles.navRow}>
        <AppButton label={t('execution.inspectionsTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('Inspections')} />
        <AppButton label={t('execution.hseTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('HSERecords')} />
        <AppButton label={t('execution.milestonesTitle')} size="sm" variant="secondary" style={styles.flex} onPress={() => navigation.navigate('Milestones')} />
      </View>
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
          ListEmptyComponent={<EmptyState title={t('execution.sitesTitle')} message={t('execution.empty')} />}
          renderItem={({ item }) => (
            <AppCard style={styles.card}>
              <AppText variant="caption" color="primary">{item.code} • {item.status.toUpperCase()}</AppText>
              <AppText variant="title" color="textPrimary">{item.name}</AppText>
              {item.location ? <AppText variant="caption" color="textSecondary">{item.location}</AppText> : null}
            </AppCard>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  navRow: { flexDirection: 'row', gap: theme.spacing.xs, marginBottom: theme.spacing.xs },
  flex: { flex: 1 },
  list: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl, marginTop: theme.spacing.xs },
  card: { gap: 4 },
});

export default SitesScreen;
