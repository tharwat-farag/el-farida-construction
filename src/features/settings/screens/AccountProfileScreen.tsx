import React from 'react';
import { StyleSheet, View } from 'react-native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppText,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const AccountProfileScreen = ({
  navigation,
}: MainStackScreenProps<'AccountProfile'>) => {
  const { t, language } = useTranslation();
  const user = useAppStore(state => state.user);
  const memberships = useAppStore(state => state.memberships);
  const logout = useAppStore(state => state.logout);

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('company.accountTitle')}
        subtitle={t('company.accountSubtitle')}
        showBack
        onBackPress={navigation.goBack}
      />

      <AppCard style={styles.card}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {user?.full_name ?? ''}
        </AppText>
        <AppText variant="body" color="textMuted" autoAlign>
          {user?.email ?? ''}
        </AppText>
      </AppCard>

      <View style={styles.list}>
        {memberships.map(m => (
          <AppCard key={m.membership_id} variant="secondary" style={styles.membershipCard}>
            <AppText variant="label" color="textPrimary" autoAlign>
              {language === 'ar' && m.company_name_ar
                ? m.company_name_ar
                : m.company_name_en}
            </AppText>
            <AppText variant="caption" color="primary" autoAlign>
              {language === 'ar' && m.role_name_ar
                ? m.role_name_ar
                : m.role_name_en}
            </AppText>
          </AppCard>
        ))}
      </View>

      <AppButton
        label={t('auth.signOut')}
        onPress={logout}
        variant="danger"
        fullWidth
        size="lg"
        style={styles.logoutBtn}
      />
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.xs,
    marginBottom: theme.spacing.lg,
  },
  list: {
    gap: theme.spacing.sm,
  },
  membershipCard: {
    gap: theme.spacing.xxs,
  },
  logoutBtn: {
    marginTop: theme.spacing.xl,
  },
});

export default AccountProfileScreen;
