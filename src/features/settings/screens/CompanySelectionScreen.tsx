import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  EmptyState,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import { ApiError, companiesService } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

interface Props {
  navigation: {
    navigate: (screen: 'CreateCompany') => void;
    goBack?: () => void;
    canGoBack?: () => boolean;
  };
}

const CompanySelectionScreen = ({ navigation }: Props) => {
  const { t, language } = useTranslation();
  const memberships = useAppStore(state => state.memberships);
  const activeCompanyId = useAppStore(state => state.activeCompanyId);
  const switchCompany = useAppStore(state => state.switchCompany);
  const refreshProfile = useAppStore(state => state.refreshProfile);
  const logout = useAppStore(state => state.logout);
  const isAuthBusy = useAppStore(state => state.isAuthBusy);

  const [inviteToken, setInviteToken] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isAccepting, setIsAccepting] = useState(false);

  const handleSelect = async (companyId: string) => {
    setError(null);
    try {
      await switchCompany(companyId);
      if (navigation.canGoBack?.()) {
        navigation.goBack?.();
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    }
  };

  const handleAcceptInvite = async () => {
    if (!inviteToken.trim()) {
      setError(t('auth.validationRequired'));
      return;
    }
    setError(null);
    setIsAccepting(true);
    try {
      const company = await companiesService.acceptInvitation(inviteToken.trim());
      setInviteToken('');
      await refreshProfile();
      await switchCompany(company.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsAccepting(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('company.selectTitle')}
        subtitle={t('company.selectSubtitle')}
        showBack={Boolean(navigation.canGoBack?.())}
        onBackPress={navigation.goBack}
      />

      {error ? (
        <AppCard variant="secondary" style={styles.errorCard}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {memberships.length === 0 ? (
        <EmptyState
          icon="business-outline"
          title={t('company.noCompaniesTitle')}
          message={t('company.noCompaniesBody')}
        />
      ) : (
        <View style={styles.list}>
          {memberships.map(m => {
            const isActive = m.company_id === activeCompanyId;
            return (
              <AppCard
                key={m.membership_id}
                onPress={() => handleSelect(m.company_id)}
                style={[styles.companyCard, isActive ? styles.activeCard : null]}
              >
                <View style={styles.iconBox}>
                  <Ionicons
                    name="business-outline"
                    size={22}
                    color={theme.colors.primary}
                  />
                </View>
                <View style={styles.cardBody}>
                  <AppText variant="title" color="textPrimary" autoAlign>
                    {language === 'ar' && m.company_name_ar
                      ? m.company_name_ar
                      : m.company_name_en}
                  </AppText>
                  <AppText variant="caption" color="textMuted" autoAlign>
                    {m.company_code} •{' '}
                    {language === 'ar' && m.role_name_ar
                      ? m.role_name_ar
                      : m.role_name_en}
                  </AppText>
                </View>
                {isActive ? (
                  <Ionicons
                    name="checkmark-circle"
                    size={22}
                    color={theme.colors.primary}
                  />
                ) : null}
              </AppCard>
            );
          })}
        </View>
      )}

      <AppButton
        label={t('company.createBtn')}
        onPress={() => navigation.navigate('CreateCompany')}
        icon="add-outline"
        fullWidth
        loading={isAuthBusy}
        style={styles.createBtn}
      />

      <AppCard style={styles.inviteCard}>
        <AppInput
          label={t('company.inviteTokenLabel')}
          value={inviteToken}
          onChangeText={setInviteToken}
          autoCapitalize="none"
          autoCorrect={false}
          leftIcon="key-outline"
        />
        <AppButton
          label={t('company.acceptInviteBtn')}
          onPress={handleAcceptInvite}
          variant="outline"
          loading={isAccepting}
          fullWidth
        />
      </AppCard>

      <AppButton
        label={t('auth.signOut')}
        onPress={logout}
        variant="ghost"
        style={styles.logoutBtn}
      />
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  errorCard: {
    marginBottom: theme.spacing.md,
  },
  list: {
    gap: theme.spacing.md,
    marginBottom: theme.spacing.lg,
  },
  companyCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.md,
  },
  activeCard: {
    borderColor: theme.colors.primary,
  },
  iconBox: {
    width: 44,
    height: 44,
    borderRadius: theme.radius.md,
    backgroundColor: theme.colors.primarySurface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardBody: {
    flex: 1,
    gap: theme.spacing.xxs,
  },
  createBtn: {
    marginBottom: theme.spacing.lg,
  },
  inviteCard: {
    gap: theme.spacing.md,
  },
  logoutBtn: {
    marginTop: theme.spacing.md,
  },
});

export default CompanySelectionScreen;
