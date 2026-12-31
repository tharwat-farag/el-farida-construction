import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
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

const InviteMemberScreen = ({
  navigation,
}: MainStackScreenProps<'InviteMember'>) => {
  const { t, language } = useTranslation();
  const activeCompanyId = useAppStore(state => state.activeCompanyId);

  const [roles, setRoles] = useState<RoleSummaryDto[]>([]);
  const [selectedRoleId, setSelectedRoleId] = useState<string>('');
  const [email, setEmail] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      if (!activeCompanyId) {
        setIsLoading(false);
        return;
      }
      try {
        const list = await companiesService.listRoles(activeCompanyId);
        if (!mounted) {
          return;
        }
        setRoles(list);
        const defaultRole = list.find(r => r.code === 'viewer') ?? list[0];
        if (defaultRole) {
          setSelectedRoleId(defaultRole.id);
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

  const handleInvite = async () => {
    if (!activeCompanyId || !email.trim() || !selectedRoleId) {
      setError(t('auth.validationRequired'));
      return;
    }
    setError(null);
    setSuccess(null);
    setIsSending(true);
    try {
      await companiesService.inviteMember(
        activeCompanyId,
        email.trim(),
        selectedRoleId,
      );
      setSuccess(t('company.inviteSent'));
      setEmail('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsSending(false);
    }
  };

  if (isLoading) {
    return <LoadingIndicator fullScreen />;
  }

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('company.inviteTitle')}
        subtitle={t('company.inviteSubtitle')}
        showBack
        onBackPress={navigation.goBack}
      />

      <AppCard style={styles.card}>
        <AppInput
          label={t('auth.email')}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
          leftIcon="mail-outline"
        />

        <AppText variant="label" color="textSecondary" autoAlign>
          {t('company.selectRoleLabel')}
        </AppText>
        <View style={styles.roleRow}>
          {roles.map(role => (
            <AppButton
              key={role.id}
              label={
                language === 'ar' && role.name_ar ? role.name_ar : role.name_en
              }
              size="sm"
              variant={selectedRoleId === role.id ? 'primary' : 'secondary'}
              onPress={() => setSelectedRoleId(role.id)}
            />
          ))}
        </View>

        {error ? (
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        ) : null}

        {success ? (
          <AppText variant="caption" color="success" autoAlign>
            {success}
          </AppText>
        ) : null}

        <AppButton
          label={t('company.inviteBtn')}
          onPress={handleInvite}
          loading={isSending}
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
  roleRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
  },
});

export default InviteMemberScreen;
