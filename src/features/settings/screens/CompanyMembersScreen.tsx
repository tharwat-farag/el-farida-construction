import React, { useCallback, useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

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
  type CompanyMemberDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const CompanyMembersScreen = ({
  navigation,
}: MainStackScreenProps<'CompanyMembers'>) => {
  const { t, language } = useTranslation();
  const activeCompanyId = useAppStore(state => state.activeCompanyId);
  const hasPermission = useAppStore(state => state.hasPermission);

  const canInvite = hasPermission('members.invite');
  const canManage = hasPermission('members.manage');
  const canAssignRole = hasPermission('roles.manage');

  const [members, setMembers] = useState<CompanyMemberDto[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMembers = useCallback(async () => {
    if (!activeCompanyId) {
      setIsLoading(false);
      return;
    }
    setError(null);
    try {
      const data = await companiesService.listMembers(activeCompanyId);
      setMembers(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [activeCompanyId, t]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const handleToggleStatus = async (member: CompanyMemberDto) => {
    if (!activeCompanyId) {
      return;
    }
    setError(null);
    try {
      await companiesService.updateMemberStatus(
        activeCompanyId,
        member.membership_id,
        !member.is_active,
      );
      await loadMembers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    }
  };

  if (isLoading) {
    return <LoadingIndicator fullScreen />;
  }

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('company.membersTitle')}
        subtitle={t('company.membersSubtitle')}
        showBack
        onBackPress={navigation.goBack}
        rightAction={
          canInvite ? (
            <AppButton
              label={t('company.inviteBtn')}
              size="sm"
              icon="person-add-outline"
              onPress={() => navigation.navigate('InviteMember')}
            />
          ) : undefined
        }
      />

      {error ? (
        <AppCard variant="secondary" style={styles.errorCard}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {members.length === 0 ? (
        <EmptyState
          icon="people-outline"
          title={t('company.noMembersTitle')}
          message={t('company.noMembersBody')}
        />
      ) : (
        <View style={styles.list}>
          {members.map(member => (
            <AppCard key={member.membership_id} style={styles.memberCard}>
              <View style={styles.memberHeader}>
                <View style={styles.memberInfo}>
                  <AppText variant="title" color="textPrimary" autoAlign>
                    {member.full_name}
                  </AppText>
                  <AppText variant="caption" color="textMuted" autoAlign>
                    {member.email}
                  </AppText>
                </View>
                <AppText
                  variant="caption"
                  color={member.is_active ? 'success' : 'error'}
                >
                  {member.is_active ? t('common.active') : t('common.inactive')}
                </AppText>
              </View>

              <AppText variant="label" color="primary" autoAlign>
                {language === 'ar' && member.role.name_ar
                  ? member.role.name_ar
                  : member.role.name_en}
              </AppText>

              <View style={styles.actions}>
                {canAssignRole ? (
                  <AppButton
                    label={t('company.updateRole')}
                    size="sm"
                    variant="secondary"
                    onPress={() =>
                      navigation.navigate('RoleAssignment', {
                        membershipId: member.membership_id,
                        memberName: member.full_name,
                        currentRoleId: member.role.id,
                      })
                    }
                  />
                ) : null}
                {canManage ? (
                  <AppButton
                    label={
                      member.is_active
                        ? t('company.deactivateMember')
                        : t('company.activateMember')
                    }
                    size="sm"
                    variant="outline"
                    onPress={() => handleToggleStatus(member)}
                  />
                ) : null}
              </View>
            </AppCard>
          ))}
        </View>
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  errorCard: {
    marginBottom: theme.spacing.md,
  },
  list: {
    gap: theme.spacing.md,
  },
  memberCard: {
    gap: theme.spacing.sm,
  },
  memberHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: theme.spacing.md,
  },
  memberInfo: {
    flex: 1,
    gap: theme.spacing.xxs,
  },
  actions: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
    marginTop: theme.spacing.xs,
  },
});

export default CompanyMembersScreen;
