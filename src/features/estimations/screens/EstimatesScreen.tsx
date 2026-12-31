import React, { useCallback, useState } from 'react';
import {
  FlatList,
  Pressable,
  RefreshControl,
  StyleSheet,
  View,
} from 'react-native';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  EmptyState,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import {
  estimatesService,
  type EstimateListItemDto,
  type EstimateStatusDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const STATUS_FILTERS: Array<EstimateStatusDto | 'all'> = [
  'all',
  'draft',
  'in_review',
  'approved',
  'rejected',
];

const EstimatesScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'Estimates'>>();
  const projectId = route.params?.projectId;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);
  const canCreate = hasPermission('estimates.create');

  const [items, setItems] = useState<EstimateListItemDto[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<EstimateStatusDto | 'all'>('all');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (isRefresh = false) => {
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      try {
        const res = await estimatesService.list({
          page: 1,
          page_size: 50,
          project_id: projectId,
          search: search.trim() || undefined,
          status: statusFilter === 'all' ? undefined : statusFilter,
        });
        setItems(res.items);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load estimates.');
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [projectId, search, statusFilter],
  );

  useFocusEffect(
    useCallback(() => {
      load(false);
    }, [load]),
  );

  const statusLabel = (s: EstimateStatusDto) => {
    switch (s) {
      case 'draft':
        return t('estimation.draft');
      case 'in_review':
        return t('estimation.inReview');
      case 'approved':
        return t('estimation.approved');
      case 'rejected':
        return t('estimation.rejected');
      case 'superseded':
        return t('estimation.superseded');
    }
  };

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader
        title={t('estimation.title')}
        subtitle={t('estimation.subtitle')}
      />

      <View style={styles.toolbar}>
        <AppInput
          placeholder={t('estimation.searchPlaceholder')}
          value={search}
          onChangeText={setSearch}
          onSubmitEditing={() => load(false)}
          returnKeyType="search"
        />
        <View style={styles.chipRow}>
          {STATUS_FILTERS.map(f => {
            const active = statusFilter === f;
            return (
              <Pressable
                key={f}
                onPress={() => setStatusFilter(f)}
                style={[styles.chip, active && styles.chipActive]}
              >
                <AppText
                  variant="caption"
                  color={active ? 'background' : 'textSecondary'}
                >
                  {f === 'all' ? t('estimation.all') : statusLabel(f)}
                </AppText>
              </Pressable>
            );
          })}
        </View>
        <View style={styles.actionRow}>
          {canCreate ? (
            <AppButton
              label={t('estimation.newEstimate')}
              size="sm"
              style={styles.flexBtn}
              onPress={() => navigation.navigate('EstimateForm', { projectId })}
            />
          ) : null}
          <AppButton
            label={t('estimation.templates')}
            variant="secondary"
            size="sm"
            style={styles.flexBtn}
            onPress={() => navigation.navigate('BOQTemplates')}
          />
        </View>
      </View>

      {loading ? (
        <LoadingIndicator />
      ) : error ? (
        <EmptyState
          title={t('estimation.emptyTitle')}
          message={error}
          actionLabel={t('estimation.retry')}
          onActionPress={() => load(false)}
        />
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={() => load(true)}
              tintColor={theme.colors.primary}
            />
          }
          contentContainerStyle={styles.listContent}
          ListEmptyComponent={
            <EmptyState
              title={t('estimation.emptyTitle')}
              message={t('estimation.emptyMessage')}
            />
          }
          renderItem={({ item }) => (
            <Pressable
              onPress={() =>
                navigation.navigate('EstimateDetails', { estimateId: item.id })
              }
            >
              <AppCard style={styles.card}>
                <View style={styles.cardTop}>
                  <AppText variant="caption" color="primary">
                    {item.estimate_number ?? 'DRAFT'} • Rev {item.revision_number}
                  </AppText>
                  <View style={styles.badge}>
                    <AppText variant="caption" color="textPrimary">
                      {statusLabel(item.status)}
                    </AppText>
                  </View>
                </View>
                <AppText variant="title" color="textPrimary">
                  {item.title}
                </AppText>
                {item.project_name ? (
                  <AppText variant="caption" color="textSecondary">
                    {item.project_code ? `${item.project_code} — ` : ''}
                    {item.project_name}
                  </AppText>
                ) : null}
                <View style={styles.amountRow}>
                  <AppText variant="caption" color="textMuted">
                    {t('estimation.finalTotal')}
                  </AppText>
                  <AppText variant="label" color="primary">
                    {item.currency_code} {Number(item.total_selling_price).toLocaleString()}
                  </AppText>
                </View>
              </AppCard>
            </Pressable>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  toolbar: {
    gap: theme.spacing.sm,
    marginBottom: theme.spacing.sm,
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
  },
  chip: {
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.xs,
    borderRadius: theme.radius.full,
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  chipActive: {
    backgroundColor: theme.colors.primary,
    borderColor: theme.colors.primary,
  },
  actionRow: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
  },
  flexBtn: {
    flex: 1,
  },
  listContent: {
    gap: theme.spacing.sm,
    paddingBottom: theme.spacing.xl,
  },
  card: {
    gap: theme.spacing.xs,
  },
  cardTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  badge: {
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 2,
    borderRadius: theme.radius.sm,
    backgroundColor: theme.colors.secondarySurface,
  },
  amountRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: theme.spacing.xs,
    paddingTop: theme.spacing.xs,
    borderTopWidth: 1,
    borderTopColor: theme.colors.border,
  },
});

export default EstimatesScreen;
