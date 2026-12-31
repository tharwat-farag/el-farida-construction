import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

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
  companiesService,
  type RoleSummaryDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const RoleAssignmentScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'RoleAssignment'>) => {
  const { t, language } = useTranslation();
  const activeCompanyId = useAppStore(state => state.activeCompanyId);
  const { membershipId, memberName, currentRoleId } = route.params;

  const [roles, setRoles] = useState<RoleSummaryDto[]>([]);
  const [selectedRoleId, setSelectedRoleId] = useState(currentRoleId);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      if (!activeCompanyId) {
        setIsLoading(false);
        return;
      }
      try {
        const list = await companiesService.listRoles(activeCompanyId);
        if (mounted) {
          setRoles(list);
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof ApiError ? err.message : t('common.error'));
        }
      } finally {
        if (mounted) {
          setIsLoading(false);
        }
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, [activeCompanyId, t]);

  const handleSave = async () => {
    if (!activeCompanyId || !selectedRoleId) {
      return;
    }
    setError(null);
    setIsSaving(true);
    try {
      await companiesService.updateMemberRole(
        activeCompanyId,
        membershipId,
        selectedRoleId,
      );
      navigation.goBack();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) {
    return <LoadingIndicator fullScreen />;
  }

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('company.roleTitle')}
        subtitle={memberName}
        showBack
        onBackPress={navigation.goBack}
      />

      <AppCard style={styles.card}>
        <AppText variant="label" color="textSecondary" autoAlign>
          {t('company.roleSubtitle')}
        </AppText>

        <View style={styles.roleList}>
          {roles.map(role => (
            <AppButton
              key={role.id}
              label={
                language === 'ar' && role.name_ar ? role.name_ar : role.name_en
              }
              variant={selectedRoleId === role.id ? 'primary' : 'secondary'}
              fullWidth
              onPress={() => setSelectedRoleId(role.id)}
            />
          ))}
        </View>

        {error ? (
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        ) : null}

        <AppButton
          label={t('common.save')}
          onPress={handleSave}
          loading={isSaving}
          fullWidth
          size="lg"
        />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.md,
  },
  roleList: {
    gap: theme.spacing.sm,
  },
});

export default RoleAssignmentScreen;
