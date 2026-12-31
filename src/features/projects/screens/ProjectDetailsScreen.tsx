import React, { useCallback, useRef, useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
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
  projectsService,
  type ProjectActivityItemDto,
  type ProjectDto,
  type ProjectMemberDto,
  type ProjectOperationalStatusDto,
  type ProjectSummaryDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const NEXT_STATUSES: Record<string, ProjectOperationalStatusDto[]> = {
  planned: ['in_progress', 'on_hold', 'cancelled'],
  in_progress: ['on_hold', 'completed', 'cancelled'],
  on_hold: ['in_progress', 'cancelled'],
  completed: [],
  cancelled: [],
  archived: [],
};

const ProjectDetailsScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'ProjectDetails'>) => {
  const { projectId } = route.params;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const canUpdate = hasPermission('projects.update');
  const canManageStatus = hasPermission('projects.manage_status');
  const canArchive = hasPermission('projects.archive');
  const canRestore = hasPermission('projects.restore');
  const canManageMembers = hasPermission('projects.manage_members');

  const [project, setProject] = useState<ProjectDto | null>(null);
  const [summary, setSummary] = useState<ProjectSummaryDto | null>(null);
  const [members, setMembers] = useState<ProjectMemberDto[]>([]);
  const [activity, setActivity] = useState<ProjectActivityItemDto[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mutatingRef = useRef(false);

  const navigateBackToProjects = useCallback(() => {
    if (navigation.canGoBack()) {
      navigation.goBack();
    } else {
      navigation.navigate('Tabs', { screen: 'Projects' });
    }
  }, [navigation]);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [detail, sum, mem, act] = await Promise.all([
        projectsService.getById(projectId),
        projectsService.getSummary(projectId),
        projectsService.listMembers(projectId),
        projectsService.getActivity(projectId),
      ]);
      setProject(detail);
      setSummary(sum);
      setMembers(mem);
      setActivity(act);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId, t]);

  useFocusEffect(
    useCallback(() => {
      loadData();
    }, [loadData]),
  );

  const statusLabel = (s: string): string => {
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
        return s;
    }
  };

  const handleStatusChange = async (target: ProjectOperationalStatusDto) => {
    if (mutatingRef.current) {
      return;
    }
    mutatingRef.current = true;
    setIsMutating(true);
    setError(null);
    try {
      await projectsService.changeStatus(projectId, target);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      mutatingRef.current = false;
      setIsMutating(false);
    }
  };

  const handleArchive = () => {
    if (mutatingRef.current) {
      return;
    }
    Alert.alert(
      t('projects.archiveConfirmTitle'),
      t('projects.archiveConfirmBody'),
      [
        { text: t('common.cancel'), style: 'cancel' },
        {
          text: t('projects.archiveAction'),
          style: 'destructive',
          onPress: async () => {
            if (mutatingRef.current) {
              return;
            }
            mutatingRef.current = true;
            setIsMutating(true);
            setError(null);
            try {
              await projectsService.archive(projectId);
              Alert.alert(
                t('projects.archiveConfirmTitle'),
                t('projects.archivedSuccess'),
                [{ text: t('common.confirm'), onPress: navigateBackToProjects }],
                { cancelable: false },
              );
            } catch (err) {
              setError(
                err instanceof ApiError ? err.message : t('common.error'),
              );
            } finally {
              mutatingRef.current = false;
              setIsMutating(false);
            }
          },
        },
      ],
    );
  };

  const handleRestore = () => {
    if (mutatingRef.current) {
      return;
    }
    Alert.alert(
      t('projects.restoreConfirmTitle'),
      t('projects.restoreConfirmBody'),
      [
        { text: t('common.cancel'), style: 'cancel' },
        {
          text: t('projects.restoreAction'),
          onPress: async () => {
            if (mutatingRef.current) {
              return;
            }
            mutatingRef.current = true;
            setIsMutating(true);
            setError(null);
            try {
              await projectsService.restore(projectId);
              Alert.alert(
                t('projects.restoreConfirmTitle'),
                t('projects.restoredSuccess'),
                [{ text: t('common.confirm'), onPress: navigateBackToProjects }],
                { cancelable: false },
              );
            } catch (err) {
              setError(
                err instanceof ApiError ? err.message : t('common.error'),
              );
            } finally {
              mutatingRef.current = false;
              setIsMutating(false);
            }
          },
        },
      ],
    );
  };

  if (isLoading) {
    return <LoadingIndicator fullScreen />;
  }

  const nextStatuses = project ? NEXT_STATUSES[project.status] ?? [] : [];

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={project?.name || t('projects.detailsTitle')}
        subtitle={
          project
            ? `${project.code} • ${
                project.activity === 'contracting'
                  ? t('projects.contracting')
                  : t('projects.development')
              }`
            : undefined
        }
        showBack
        onBackPress={navigateBackToProjects}
      />

      {error ? (
        <AppCard variant="secondary" style={styles.section}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {project ? (
        <>
          <View style={styles.actionsRow}>
            {canUpdate && project.status !== 'archived' ? (
              <AppButton
                label={t('projects.editProject')}
                icon="create-outline"
                size="sm"
                variant="primary"
                onPress={() =>
                  navigation.navigate('ProjectForm', { projectId })
                }
                style={styles.flex}
              />
            ) : null}
            <AppButton
              label={t('projects.manageTeam')}
              icon="people-outline"
              size="sm"
              variant="secondary"
              onPress={() =>
                navigation.navigate('ProjectMembers', {
                  projectId,
                  projectName: project.name,
                })
              }
              style={styles.flex}
            />
          </View>

          {summary ? (
            <View style={styles.summaryGrid}>
              <AppCard variant="secondary" style={styles.summaryCard}>
                <AppText variant="caption" color="textMuted">
                  {t('projects.budgetLabel')}
                </AppText>
                <AppText variant="label" color="primary">
                  {summary.budget_amount} {summary.currency_code}
                </AppText>
              </AppCard>
              <AppCard variant="secondary" style={styles.summaryCard}>
                <AppText variant="caption" color="textMuted">
                  {t('projects.actualExpensesLabel')}
                </AppText>
                <AppText variant="label" color="textPrimary">
                  {summary.actual_expenses} {summary.currency_code}
                </AppText>
              </AppCard>
              <AppCard variant="secondary" style={styles.summaryCard}>
                <AppText variant="caption" color="textMuted">
                  {t('projects.remainingBudgetLabel')}
                </AppText>
                <AppText variant="label" color="success">
                  {summary.remaining_budget} {summary.currency_code}
                </AppText>
              </AppCard>
              <AppCard variant="secondary" style={styles.summaryCard}>
                <AppText variant="caption" color="textMuted">
                  {t('projects.progressLabel')}
                </AppText>
                <AppText variant="label" color="info">
                  {Number(summary.progress_percent).toFixed(0)}%
                </AppText>
              </AppCard>
            </View>
          ) : null}

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('projects.sectionOverview')}
            </AppText>
            <AppText variant="caption" color="primary" autoAlign>
              {t('projects.statusLabel')}: {statusLabel(project.status)}
            </AppText>
            {project.description ? (
              <AppText variant="body" color="textSecondary" autoAlign>
                {project.description}
              </AppText>
            ) : null}
            {project.location || project.city ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {[project.location, project.city, project.country]
                  .filter(Boolean)
                  .join(', ')}
              </AppText>
            ) : null}
            {project.start_date || project.expected_completion_date ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('projects.sectionTimeline')}:{' '}
                {[project.start_date, project.expected_completion_date]
                  .filter(Boolean)
                  .join(' → ')}
              </AppText>
            ) : null}
          </AppCard>

          {canManageStatus && nextStatuses.length > 0 ? (
            <AppCard style={styles.section}>
              <AppText variant="title" color="textPrimary" autoAlign>
                {t('projects.statusActionsTitle')}
              </AppText>
              <View style={styles.chipRow}>
                {nextStatuses.map(st => (
                  <AppButton
                    key={st}
                    label={statusLabel(st)}
                    size="sm"
                    variant="outline"
                    disabled={isMutating}
                    onPress={() => handleStatusChange(st)}
                  />
                ))}
              </View>
            </AppCard>
          ) : null}

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('procurement.materialRequestsTitle')}
            </AppText>
            <View style={styles.chipRow}>
              <AppButton
                label={t('procurement.openMaterialRequests')}
                size="sm"
                variant="outline"
                onPress={() =>
                  navigation.navigate('MaterialRequests', { projectId })
                }
              />
              <AppButton
                label={t('procurement.openCostSummary')}
                size="sm"
                variant="secondary"
                onPress={() =>
                  navigation.navigate('ProjectMaterialCostSummary', {
                    projectId,
                    projectName: project.name,
                  })
                }
              />
            </View>
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('projects.sectionCustomer')}
            </AppText>
            {project.customer_id && project.customer_name ? (
              <>
                <AppText variant="label" color="textSecondary" autoAlign>
                  {project.customer_name} ({project.customer_code})
                </AppText>
                <AppButton
                  label={t('projects.viewCustomer')}
                  size="sm"
                  variant="outline"
                  onPress={() =>
                    navigation.navigate('CustomerDetails', {
                      customerId: project.customer_id!,
                    })
                  }
                />
              </>
            ) : (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('projects.noCustomerLinked')}
              </AppText>
            )}
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('projects.sectionTeam')} ({members.length})
            </AppText>
            {members.length === 0 ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('projects.noMembersYet')}
              </AppText>
            ) : (
              members.map(m => (
                <AppText
                  key={m.id}
                  variant="caption"
                  color="textSecondary"
                  autoAlign
                >
                  {m.full_name} — {m.project_role}
                </AppText>
              ))
            )}
            {canManageMembers ? (
              <AppButton
                label={t('projects.manageTeam')}
                size="sm"
                variant="secondary"
                onPress={() =>
                  navigation.navigate('ProjectMembers', {
                    projectId,
                    projectName: project.name,
                  })
                }
              />
            ) : null}
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('projects.sectionDocuments')}
            </AppText>
            <AppText variant="caption" color="textMuted" autoAlign>
              {t('projects.comingSoonDocs')}
            </AppText>
          </AppCard>

          <AppCard style={styles.section}>
            <AppText variant="title" color="textPrimary" autoAlign>
              {t('projects.sectionActivity')}
            </AppText>
            {activity.length === 0 ? (
              <AppText variant="caption" color="textMuted" autoAlign>
                {t('projects.noActivityYet')}
              </AppText>
            ) : (
              activity.map(item => (
                <AppText
                  key={item.id}
                  variant="caption"
                  color="textSecondary"
                  autoAlign
                >
                  {item.action} •{' '}
                  {new Date(item.created_at).toLocaleDateString()}
                </AppText>
              ))
            )}
          </AppCard>

          {canArchive && project.status !== 'archived' ? (
            <AppButton
              label={t('projects.archiveAction')}
              onPress={handleArchive}
              loading={isMutating}
              disabled={isMutating}
              variant="danger"
              fullWidth
              icon="archive-outline"
              style={styles.bottomBtn}
            />
          ) : null}

          {canRestore && project.status === 'archived' ? (
            <AppButton
              label={t('projects.restoreAction')}
              onPress={handleRestore}
              loading={isMutating}
              disabled={isMutating}
              variant="primary"
              fullWidth
              icon="refresh-outline"
              style={styles.bottomBtn}
            />
          ) : null}
        </>
      ) : null}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  section: {
    marginBottom: theme.spacing.md,
    gap: theme.spacing.xs,
  },
  actionsRow: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
    marginBottom: theme.spacing.md,
  },
  flex: {
    flex: 1,
  },
  summaryGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
    marginBottom: theme.spacing.md,
  },
  summaryCard: {
    width: '48%',
    gap: theme.spacing.xxs,
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
    marginTop: theme.spacing.xs,
  },
  bottomBtn: {
    marginTop: theme.spacing.sm,
    marginBottom: theme.spacing.xxxl,
  },
});

export default ProjectDetailsScreen;
