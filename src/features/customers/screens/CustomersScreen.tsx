import React, { useCallback, useEffect, useState } from 'react';
import {
  FlatList,
  RefreshControl,
  StyleSheet,
  View,
} from 'react-native';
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
  customersService,
  type CustomerDto,
  type CustomerSortByDto,
  type CustomerStatusDto,
  type CustomerTypeDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const STATUS_FILTERS: Array<CustomerStatusDto | undefined> = [
  undefined,
  'active',
  'lead',
  'inactive',
  'archived',
];

const CustomersScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);
  const canCreate = hasPermission('customers.create');

  const [customers, setCustomers] = useState<CustomerDto[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [hasNextPage, setHasNextPage] = useState(false);

  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState<CustomerTypeDto | undefined>();
  const [statusFilter, setStatusFilter] = useState<
    CustomerStatusDto | undefined
  >();
  const [sortBy, setSortBy] = useState<CustomerSortByDto>('created_at');

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchCustomers = useCallback(
    async (targetPage: number, append: boolean, signal?: AbortSignal) => {
      if (append) {
        setIsLoadingMore(true);
      } else {
        setError(null);
      }

      try {
        const res = await customersService.list(
          {
            page: targetPage,
            page_size: 20,
            search: search.trim() || undefined,
            customer_type: typeFilter,
            status: statusFilter,
            include_archived: statusFilter === 'archived',
            sort_by: sortBy,
            sort_order: sortBy === 'created_at' ? 'desc' : 'asc',
          },
          signal,
        );
        setCustomers(prev => (append ? [...prev, ...res.items] : res.items));
        setTotal(res.total);
        setPage(res.page);
        setHasNextPage(res.has_next_page);
      } catch (err) {
        if (err instanceof ApiError && err.code === 'NETWORK_ERROR') {
          if (signal?.aborted) {
            return;
          }
        }
        setError(err instanceof ApiError ? err.message : t('common.error'));
      } finally {
        setIsLoading(false);
        setIsRefreshing(false);
        setIsLoadingMore(false);
      }
    },
    [search, typeFilter, statusFilter, sortBy, t],
  );

  useFocusEffect(
    useCallback(() => {
      const controller = new AbortController();
      fetchCustomers(1, false, controller.signal);
      return () => controller.abort();
    }, [fetchCustomers]),
  );

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      fetchCustomers(1, false, controller.signal);
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [search, typeFilter, statusFilter, sortBy, fetchCustomers]);

  const handleRefresh = () => {
    setIsRefreshing(true);
    fetchCustomers(1, false);
  };

  const handleLoadMore = () => {
    if (!hasNextPage || isLoadingMore) {
      return;
    }
    fetchCustomers(page + 1, true);
  };

  const statusLabel = (s?: CustomerStatusDto): string => {
    switch (s) {
      case 'lead':
        return t('customers.statusLead');
      case 'active':
        return t('customers.statusActive');
      case 'inactive':
        return t('customers.statusInactive');
      case 'archived':
        return t('customers.statusArchived');
      default:
        return t('customers.allStatuses');
    }
  };

  const renderItem = ({ item }: { item: CustomerDto }) => (
    <AppCard
      onPress={() =>
        navigation.navigate('CustomerDetails', { customerId: item.id })
      }
      style={styles.card}
    >
      <View style={styles.cardTop}>
        <View style={styles.avatar}>
          <Ionicons
            name={
              item.customer_type === 'corporate'
                ? 'business-outline'
                : 'person-outline'
            }
            size={20}
            color={theme.colors.primary}
          />
        </View>
        <View style={styles.cardInfo}>
          <AppText variant="title" color="textPrimary" autoAlign numberOfLines={1}>
            {item.display_name || item.name}
          </AppText>
          <AppText variant="caption" color="textMuted" autoAlign>
            {item.code} •{' '}
            {item.customer_type === 'corporate'
              ? t('customers.corporate')
              : t('customers.individual')}
          </AppText>
        </View>
        <View
          style={[
            styles.statusBadge,
            item.status === 'active'
              ? styles.statusActive
              : item.status === 'lead'
              ? styles.statusLead
              : styles.statusMuted,
          ]}
        >
          <AppText
            variant="caption"
            color={
              item.status === 'active'
                ? 'success'
                : item.status === 'lead'
                ? 'info'
                : 'textMuted'
            }
          >
            {statusLabel(item.status)}
          </AppText>
        </View>
      </View>

      <View style={styles.cardMeta}>
        {item.phone ? (
          <AppText variant="caption" color="textSecondary" autoAlign>
            {item.phone}
          </AppText>
        ) : null}
        {item.email ? (
          <AppText
            variant="caption"
            color="textMuted"
            autoAlign
            numberOfLines={1}
          >
            {item.email}
          </AppText>
        ) : null}
        {item.project_count > 0 ? (
          <AppText variant="caption" color="primary" autoAlign>
            {t('customers.projectsCountLabel')}: {item.project_count}
          </AppText>
        ) : null}
      </View>
    </AppCard>
  );

  return (
    <ScreenContainer>
      <AppHeader
        title={t('customers.title')}
        subtitle={`${t('customers.totalResults')}: ${total}`}
        showBack={false}
        rightAction={
          canCreate ? (
            <AppButton
              label={t('customers.addCustomer')}
              size="sm"
              icon="add-outline"
              onPress={() => navigation.navigate('CustomerForm')}
            />
          ) : undefined
        }
      />

      <AppInput
        value={search}
        onChangeText={setSearch}
        placeholder={t('customers.searchPlaceholder')}
        leftIcon="search-outline"
        containerStyle={styles.searchBox}
      />

      <View style={styles.filterRow}>
        {([undefined, 'individual', 'corporate'] as const).map(val => (
          <AppButton
            key={val ?? 'all-type'}
            label={
              val === 'individual'
                ? t('customers.individual')
                : val === 'corporate'
                ? t('customers.corporate')
                : t('customers.allTypes')
            }
            size="sm"
            variant={typeFilter === val ? 'primary' : 'secondary'}
            onPress={() => setTypeFilter(val)}
          />
        ))}
        <AppButton
          label={
            sortBy === 'created_at'
              ? t('customers.sortNewest')
              : sortBy === 'name'
              ? t('customers.sortName')
              : t('customers.sortCode')
          }
          size="sm"
          variant="outline"
          icon="swap-vertical-outline"
          onPress={() =>
            setSortBy(prev =>
              prev === 'created_at'
                ? 'name'
                : prev === 'name'
                ? 'code'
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
            onPress={() => fetchCustomers(1, false)}
          />
        </AppCard>
      ) : null}

      {isLoading ? (
        <LoadingIndicator />
      ) : (
        <FlatList
          data={customers}
          keyExtractor={item => item.id}
          renderItem={renderItem}
          contentContainerStyle={styles.listContent}
          refreshControl={
            <RefreshControl
              refreshing={isRefreshing}
              onRefresh={handleRefresh}
              tintColor={theme.colors.primary}
            />
          }
          onEndReached={handleLoadMore}
          onEndReachedThreshold={0.4}
          ListEmptyComponent={
            <EmptyState
              icon="people-outline"
              title={t('customers.emptyTitle')}
              message={t('customers.emptyMessage')}
              actionLabel={canCreate ? t('customers.addCustomer') : undefined}
              onActionPress={
                canCreate
                  ? () => navigation.navigate('CustomerForm')
                  : undefined
              }
            />
          }
          ListFooterComponent={
            hasNextPage ? (
              <AppButton
                label={t('customers.loadMore')}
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
  searchBox: {
    marginBottom: theme.spacing.sm,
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
  avatar: {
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
  statusBadge: {
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.xxs,
    borderRadius: theme.radius.full,
  },
  statusActive: {
    backgroundColor: theme.colors.successSurface,
  },
  statusLead: {
    backgroundColor: theme.colors.infoSurface,
  },
  statusMuted: {
    backgroundColor: theme.colors.secondarySurface,
  },
  cardMeta: {
    gap: theme.spacing.xxs,
  },
  loadMoreBtn: {
    marginTop: theme.spacing.sm,
  },
});

export default CustomersScreen;
