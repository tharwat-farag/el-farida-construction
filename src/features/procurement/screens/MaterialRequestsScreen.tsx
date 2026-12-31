import React, { useCallback, useState } from 'react';
import { StyleSheet, TouchableOpacity, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppText,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import {
  ApiError,
  procurementService,
  type MaterialRequestStatusDto,
  type MaterialRequestSummaryDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const STATUS_FILTERS: Array<MaterialRequestStatusDto | 'all'> = [
  'all',
  'draft',
  'submitted',
  'partially_approved',
  'approved',
  'returned',
  'rejected',
];

const MaterialRequestsScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'MaterialRequests'>) => {
  const projectId = route.params?.projectId;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);
  const canCreate = hasPermission('material_requests.create');

  const [items, setItems] = useState<MaterialRequestSummaryDto[]>([]);
  const [statusFilter, setStatusFilter] = useState<MaterialRequestStatusDto | 'all'>('all');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await procurementService.listMaterialRequests({
        project_id: projectId,
        status: statusFilter === 'all' ? undefined : statusFilter,
        page: 1,
        page_size: 50,
      });
      setItems(res.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId, statusFilter, t]);

  useFocusEffect(
    useCallback(() => {
      loadData();
    }, [loadData]),
  );

  const statusLabel = (s: string): string => {
    switch (s) {
      case 'all':
        return t('procurement.statusAll');
      case 'draft':
        return t('procurement.statusDraft');
      case 'submitted':
        return t('procurement.statusSubmitted');
      case 'partially_approved':
        return t('procurement.statusPartiallyApproved');
      case 'approved':
        return t('procurement.statusApproved');
      case 'rejected':
        return t('procurement.statusRejected');
      case 'returned':
        return t('procurement.statusReturned');
      case 'cancelled':
        return t('procurement.statusCancelled');
      default:
        return s;
    }
  };

  return (
    <ScreenContainer scrollable contentContainerStyle={styles.container}>
      <AppHeader
        title={t('procurement.materialRequestsTitle')}
        showBack
        onBackPress={() => navigation.goBack()}
      />

      {projectId && canCreate ? (
        <AppButton
          label={t('procurement.newRequest')}
          size="sm"
          icon="add-outline"
          onPress={() =>
            navigation.navigate('MaterialRequestForm', { projectId })
          }
        />
      ) : null}

      <View style={styles.chipRow}>
        {STATUS_FILTERS.map(sf => (
          <AppButton
            key={sf}
            label={statusLabel(sf)}
            size="sm"
            variant={statusFilter === sf ? 'primary' : 'outline'}
            onPress={() => setStatusFilter(sf)}
          />
        ))}
      </View>

      {error ? (
        <AppCard variant="secondary">
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {isLoading ? (
        <LoadingIndicator />
      ) : items.length === 0 ? (
        <AppCard>
          <AppText variant="label" color="textMuted" align="center">
            {t('procurement.emptyRequests')}
          </AppText>
        </AppCard>
      ) : (
        items.map(item => (
          <TouchableOpacity
            key={item.id}
            activeOpacity={0.8}
            onPress={() =>
              navigation.navigate('MaterialRequestDetails', { mrId: item.id })
            }
          >
            <AppCard style={styles.card}>
              <View style={styles.rowBetween}>
                <AppText variant="title" color="textPrimary">
                  {item.request_number}
                </AppText>
                <AppText variant="caption" color="primary">
                  {statusLabel(item.status)}
                </AppText>
              </View>
              <View style={styles.rowBetween}>
                <AppText variant="caption" color="textMuted">
                  {t('procurement.priorityLabel')}: {item.priority}
                </AppText>
                <AppText variant="caption" color="textSecondary">
                  {t('procurement.linesSection')}: {item.line_count}
                </AppText>
              </View>
              {item.required_date ? (
                <AppText variant="caption" color="textMuted" autoAlign>
                  {t('procurement.requiredDateLabel')}: {item.required_date}
                </AppText>
              ) : null}
            </AppCard>
          </TouchableOpacity>
        ))
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  container: {
    gap: theme.spacing.md,
    paddingBottom: theme.spacing.xl,
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
  },
  card: {
    gap: theme.spacing.xs,
  },
  rowBetween: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
});

export default MaterialRequestsScreen;
