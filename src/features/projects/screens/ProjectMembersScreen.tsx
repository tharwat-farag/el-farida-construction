import React, { useCallback, useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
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
  companiesService,
  projectsService,
  type CompanyMemberDto,
  type ProjectMemberDto,
  type ProjectRoleDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const PROJECT_ROLES: ProjectRoleDto[] = [
  'project_manager',
  'engineer',
  'accountant',
  'supervisor',
  'viewer',
];

const ProjectMembersScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'ProjectMembers'>) => {
  const { projectId, projectName } = route.params;
  const { t } = useTranslation();
  const activeCompanyId = useAppStore(state => state.activeCompanyId);
  const hasPermission = useAppStore(state => state.hasPermission);
  const canManage = hasPermission('projects.manage_members');

  const [members, setMembers] = useState<ProjectMemberDto[]>([]);
  const [companyMembers, setCompanyMembers] = useState<CompanyMemberDto[]>([]);
  const [selectedRole, setSelectedRole] = useState<ProjectRoleDto>('engineer');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [pm, cm] = await Promise.all([
        projectsService.listMembers(projectId),
        activeCompanyId && canManage
          ? companiesService.listMembers(activeCompanyId)
          : Promise.resolve([]),
      ]);
      setMembers(pm);
      setCompanyMembers(cm.filter(m => m.is_active));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId, activeCompanyId, canManage, t]);

  useFocusEffect(
    useCallback(() => {
      loadData();
    }, [loadData]),
  );

  const roleLabel = (role: ProjectRoleDto): string => {
    switch (role) {
      case 'project_manager':
        return t('projects.rolePM');
      case 'engineer':
        return t('projects.roleEngineer');
      case 'accountant':
        return t('projects.roleAccountant');
      case 'supervisor':
        return t('projects.roleSupervisor');
      default:
        return t('projects.roleViewer');
    }
  };

  const handleAdd = async (userId: string) => {
    setError(null);
    try {
      await projectsService.addMember(projectId, userId, selectedRole);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    }
  };

  const handleRemove = (member: ProjectMemberDto) => {
    Alert.alert(
      t('projects.removeMember'),
      member.full_name,
      [
        { text: t('common.cancel'), style: 'cancel' },
        {
          text: t('projects.removeMember'),
          style: 'destructive',
          onPress: async () => {
            setError(null);
            try {
              await projectsService.removeMember(projectId, member.id);
              await loadData();
            } catch (err) {
              setError(
                err instanceof ApiError ? err.message : t('common.error'),
              );
            }
          },
        },
      ],
    );
  };

  const navigateBackSafe = () => {
    if (navigation.canGoBack()) {
      navigation.goBack();
    } else {
      navigation.navigate('ProjectDetails', { projectId });
    }
  };

  if (isLoading) {
    return <LoadingIndicator fullScreen />;
  }

  const assignedUserIds = new Set(members.map(m => m.user_id));
  const availableCompanyMembers = companyMembers.filter(
    cm => !assignedUserIds.has(cm.user_id),
  );

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('projects.membersTitle')}
        subtitle={projectName}
        showBack
        onBackPress={navigateBackSafe}
      />

      {error ? (
        <AppCard variant="secondary" style={styles.section}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {members.length === 0 ? (
        <EmptyState
          icon="people-outline"
          title={t('projects.noMembersYet')}
        />
      ) : (
        <View style={styles.list}>
          {members.map(member => (
            <AppCard key={member.id} style={styles.memberCard}>
              <View style={styles.memberInfo}>
                <AppText variant="title" color="textPrimary" autoAlign>
                  {member.full_name}
                </AppText>
                <AppText variant="caption" color="textMuted" autoAlign>
                  {member.email}
                </AppText>
                <AppText variant="caption" color="primary" autoAlign>
                  {roleLabel(member.project_role)}
                </AppText>
              </View>
              {canManage ? (
                <AppButton
                  label={t('projects.removeMember')}
                  size="sm"
                  variant="outline"
                  onPress={() => handleRemove(member)}
                />
              ) : null}
            </AppCard>
          ))}
        </View>
      )}

      {canManage && availableCompanyMembers.length > 0 ? (
        <AppCard style={styles.addCard}>
          <AppText variant="title" color="textPrimary" autoAlign>
            {t('projects.addMember')}
          </AppText>
          <View style={styles.roleRow}>
            {PROJECT_ROLES.map(r => (
              <AppButton
                key={r}
                label={roleLabel(r)}
                size="sm"
                variant={selectedRole === r ? 'primary' : 'secondary'}
                onPress={() => setSelectedRole(r)}
              />
            ))}
          </View>
          {availableCompanyMembers.map(cm => (
            <View key={cm.user_id} style={styles.availableRow}>
              <View style={styles.memberInfo}>
                <AppText variant="label" color="textPrimary" autoAlign>
                  {cm.full_name}
                </AppText>
                <AppText variant="caption" color="textMuted" autoAlign>
                  {cm.email}
                </AppText>
              </View>
              <AppButton
                label={t('projects.addMember')}
                size="sm"
                onPress={() => handleAdd(cm.user_id)}
              />
            </View>
          ))}
        </AppCard>
      ) : null}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  section: {
    marginBottom: theme.spacing.md,
  },
  list: {
    gap: theme.spacing.sm,
    marginBottom: theme.spacing.lg,
  },
  memberCard: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: theme.spacing.md,
  },
  memberInfo: {
    flex: 1,
    gap: theme.spacing.xxs,
  },
  addCard: {
    gap: theme.spacing.md,
    marginBottom: theme.spacing.xxxl,
  },
  roleRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
  },
  availableRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: theme.spacing.sm,
  },
});

export default ProjectMembersScreen;
