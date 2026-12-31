import React, { useCallback, useEffect, useState } from 'react';
import { FlatList, RefreshControl, StyleSheet, View } from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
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
  ApiError,
  projectsService,
  type ProjectActivityDto,
  type ProjectDto,
  type ProjectSortByDto,
  type ProjectStatsCountsDto,
  type ProjectStatusDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const STATUS_FILTERS: Array<ProjectStatusDto | undefined> = [
  undefined,
  'planned',
  'in_progress',
  'on_hold',
  'completed',
  'cancelled',
  'archived',
];

const EMPTY_COUNTS: ProjectStatsCountsDto = {
  total: 0,
  planned: 0,
  in_progress: 0,
  on_hold: 0,
  completed: 0,
  cancelled: 0,
  archived: 0,
};

const ProjectsScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);
  const canCreate = hasPermission('projects.create');

  const [projects, setProjects] = useState<ProjectDto[]>([]);
  const [counts, setCounts] = useState<ProjectStatsCountsDto>(EMPTY_COUNTS);
  const [page, setPage] = useState(1);
  const [hasNextPage, setHasNextPage] = useState(false);

  const [search, setSearch] = useState('');
  const [activityFilter, setActivityFilter] = useState<
    ProjectActivityDto | undefined
  >();
  const [statusFilter, setStatusFilter] = useState<
    ProjectStatusDto | undefined
  >();
  const [sortBy, setSortBy] = useState<ProjectSortByDto>('created_at');

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchProjects = useCallback(
    async (targetPage: number, append: boolean, signal?: AbortSignal) => {
      if (append) {
        setIsLoadingMore(true);
      } else {
        setError(null);
      }

      try {
        const res = await projectsService.list(
          {
            page: targetPage,
            page_size: 20,
            search: search.trim() || undefined,
            activity: activityFilter,
            status: statusFilter,
            include_archived: statusFilter === 'archived',
            sort_by: sortBy,
            sort_order: sortBy === 'created_at' ? 'desc' : 'asc',
          },
          signal,
        );
        setProjects(prev => (append ? [...prev, ...res.items] : res.items));
        setCounts(res.counts);
        setPage(res.page);
        setHasNextPage(res.has_next_page);
      } catch (err) {
        if (err instanceof ApiError && err.code === 'NETWORK_ERROR' && signal?.aborted) {
          return;
        }
        setError(err instanceof ApiError ? err.message : t('common.error'));
      } finally {
        setIsLoading(false);
        setIsRefreshing(false);
        setIsLoadingMore(false);
      }
    },
    [search, activityFilter, statusFilter, sortBy, t],
  );

  useFocusEffect(
    useCallback(() => {
      const controller = new AbortController();
      fetchProjects(1, false, controller.signal);
      return () => controller.abort();
    }, [fetchProjects]),
  );

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      fetchProjects(1, false, controller.signal);
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [search, activityFilter, statusFilter, sortBy, fetchProjects]);

  const statusLabel = (s?: ProjectStatusDto): string => {
    switch (s) {
      case 'planned':
        return t('projects.statusPlanned');
      case 'in_progress':
        return t('projects.statusInProgress');
      case 'on_hold':
        return t('projects.statusOnHold');
      case 'completed':
        return t('projects.statusCompleted');
      case 'cancelled':
        return t('projects.statusCancelled');
      case 'archived':
        return t('projects.statusArchived');
      default:
        return t('projects.allStatuses');
    }
  };

  const handleLoadMore = () => {
    if (!hasNextPage || isLoadingMore) {
      return;
    }
    fetchProjects(page + 1, true);
  };

  const renderItem = ({ item }: { item: ProjectDto }) => {
    const progress = Number(item.progress_percent ?? 0);
    return (
      <AppCard
        onPress={() =>
          navigation.navigate('ProjectDetails', { projectId: item.id })
        }
        style={styles.card}
      >
        <View style={styles.cardTop}>
          <View style={styles.iconBox}>
            <Ionicons
              name={
                item.activity === 'contracting'
                  ? 'construct-outline'
                  : 'business-outline'
              }
              size={20}
              color={theme.colors.primary}
            />
          </View>
          <View style={styles.cardInfo}>
            <AppText
              variant="title"
              color="textPrimary"
              autoAlign
              numberOfLines={1}
            >
              {item.name}
            </AppText>
            <AppText variant="caption" color="textMuted" autoAlign>
              {item.code} •{' '}
              {item.activity === 'contracting'
                ? t('projects.contracting')
                : t('projects.development')}
            </AppText>
          </View>
          <View style={styles.statusPill}>
            <AppText
              variant="caption"
              color={
                item.status === 'completed'
                  ? 'success'
                  : item.status === 'in_progress'
                  ? 'primary'
                  : item.status === 'on_hold'
                  ? 'warning'
                  : item.status === 'cancelled'
                  ? 'error'
                  : 'textMuted'
              }
            >
              {statusLabel(item.status)}
            </AppText>
          </View>
        </View>

        <View style={styles.metaRow}>
          {item.customer_name ? (
            <AppText variant="caption" color="textSecondary" autoAlign>
              {item.customer_name}
            </AppText>
          ) : null}
          {item.start_date || item.expected_completion_date ? (
            <AppText variant="caption" color="textMuted" autoAlign>
              {[item.start_date, item.expected_completion_date]
                .filter(Boolean)
                .join(' → ')}
            </AppText>
          ) : null}
        </View>

        <View style={styles.progressWrap}>
          <View style={styles.progressTrack}>
            <View
              style={[
                styles.progressFill,
                { width: `${Math.max(0, Math.min(100, progress))}%` },
              ]}
            />
          </View>
          <AppText variant="caption" color="primary">
            {progress.toFixed(0)}%
          </AppText>
        </View>
      </AppCard>
    );
  };

  return (
    <ScreenContainer>
      <AppHeader
        title={t('projects.title')}
        subtitle={t('projects.subtitle')}
        showBack={false}
        rightAction={
          canCreate ? (
            <AppButton
              label={t('projects.addProject')}
              size="sm"
              icon="add-outline"
              onPress={() => navigation.navigate('ProjectForm')}
            />
          ) : undefined
        }
      />

      <View style={styles.statsRow}>
        <AppCard variant="secondary" style={styles.statCard} padded={false}>
          <AppText variant="h3" color="primary">
            {counts.total}
          </AppText>
          <AppText variant="caption" color="textMuted">
            {t('projects.statTotal')}
          </AppText>
        </AppCard>
        <AppCard variant="secondary" style={styles.statCard} padded={false}>
          <AppText variant="h3" color="info">
            {counts.in_progress}
          </AppText>
          <AppText variant="caption" color="textMuted">
            {t('projects.statActive')}
          </AppText>
        </AppCard>
        <AppCard variant="secondary" style={styles.statCard} padded={false}>
          <AppText variant="h3" color="success">
            {counts.completed}
          </AppText>
          <AppText variant="caption" color="textMuted">
            {t('projects.statCompleted')}
          </AppText>
        </AppCard>
        <AppCard variant="secondary" style={styles.statCard} padded={false}>
          <AppText variant="h3" color="warning">
            {counts.on_hold}
          </AppText>
          <AppText variant="caption" color="textMuted">
            {t('projects.statOnHold')}
          </AppText>
        </AppCard>
      </View>

      <AppInput
        value={search}
        onChangeText={setSearch}
        placeholder={t('projects.searchPlaceholder')}
        leftIcon="search-outline"
        containerStyle={styles.searchBox}
      />

      <View style={styles.filterRow}>
        {([undefined, 'contracting', 'development'] as const).map(act => (
          <AppButton
            key={act ?? 'all-act'}
            label={
              act === 'contracting'
                ? t('projects.contracting')
                : act === 'development'
                ? t('projects.development')
                : t('projects.allActivities')
            }
            size="sm"
            variant={activityFilter === act ? 'primary' : 'secondary'}
            onPress={() => setActivityFilter(act)}
          />
        ))}
        <AppButton
          label={
            sortBy === 'created_at'
              ? t('projects.sortNewest')
              : sortBy === 'name'
              ? t('projects.sortName')
              : sortBy === 'start_date'
              ? t('projects.sortStartDate')
              : t('projects.sortProgress')
          }
          size="sm"
          variant="outline"
          icon="swap-vertical-outline"
          onPress={() =>
            setSortBy(prev =>
              prev === 'created_at'
                ? 'name'
                : prev === 'name'
                ? 'start_date'
                : prev === 'start_date'
                ? 'progress_percent'
                : 'created_at',
            )
          }
        />
      </View>

      <View style={styles.filterRow}>
        {STATUS_FILTERS.map(st => (
          <AppButton
            key={st ?? 'all-status'}
            label={statusLabel(st)}
            size="sm"
            variant={statusFilter === st ? 'primary' : 'ghost'}
            onPress={() => setStatusFilter(st)}
          />
        ))}
      </View>

      {error ? (
        <AppCard variant="secondary" style={styles.errorCard}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
          <AppButton
            label={t('common.retry')}
            size="sm"
            variant="outline"
            onPress={() => fetchProjects(1, false)}
          />
        </AppCard>
      ) : null}

      {isLoading ? (
        <LoadingIndicator />
      ) : (
        <FlatList
          data={projects}
          keyExtractor={item => item.id}
          renderItem={renderItem}
          contentContainerStyle={styles.listContent}
          refreshControl={
            <RefreshControl
              refreshing={isRefreshing}
              onRefresh={() => {
                setIsRefreshing(true);
                fetchProjects(1, false);
              }}
              tintColor={theme.colors.primary}
            />
          }
          onEndReached={handleLoadMore}
          onEndReachedThreshold={0.4}
          ListEmptyComponent={
            <EmptyState
              icon="business-outline"
              title={t('projects.emptyTitle')}
              message={t('projects.emptyMessage')}
              actionLabel={canCreate ? t('projects.addProject') : undefined}
              onActionPress={
                canCreate ? () => navigation.navigate('ProjectForm') : undefined
              }
            />
          }
          ListFooterComponent={
            hasNextPage ? (
              <AppButton
                label={t('projects.loadMore')}
                onPress={handleLoadMore}
                loading={isLoadingMore}
                variant="outline"
                size="sm"
                style={styles.loadMoreBtn}
              />
            ) : undefined
          }
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  statsRow: {
    flexDirection: 'row',
    gap: theme.spacing.xs,
    marginBottom: theme.spacing.sm,
  },
  statCard: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: theme.spacing.sm,
    paddingHorizontal: theme.spacing.xs,
  },
  searchBox: {
    marginBottom: theme.spacing.xs,
  },
  filterRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
    marginBottom: theme.spacing.xs,
  },
  errorCard: {
    gap: theme.spacing.sm,
    marginVertical: theme.spacing.sm,
  },
  listContent: {
    paddingTop: theme.spacing.sm,
    paddingBottom: theme.spacing.xxxl,
    gap: theme.spacing.md,
  },
  card: {
    gap: theme.spacing.sm,
  },
  cardTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.md,
  },
  iconBox: {
    width: 42,
    height: 42,
    borderRadius: theme.radius.md,
    backgroundColor: theme.colors.primarySurface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardInfo: {
    flex: 1,
    gap: theme.spacing.xxs,
  },
  statusPill: {
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.xxs,
    borderRadius: theme.radius.full,
    backgroundColor: theme.colors.secondarySurface,
  },
  metaRow: {
    gap: theme.spacing.xxs,
  },
  progressWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
  },
  progressTrack: {
    flex: 1,
    height: 6,
    borderRadius: theme.radius.full,
    backgroundColor: theme.colors.secondarySurface,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.full,
  },
  loadMoreBtn: {
    marginTop: theme.spacing.sm,
  },
});

export default ProjectsScreen;
