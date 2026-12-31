import React from 'react';
import { StyleSheet, View } from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import {
  AppButton,
  AppCard,
  AppText,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const SessionExpiredScreen = () => {
  const { t } = useTranslation();
  const logout = useAppStore(state => state.logout);

  return (
    <ScreenContainer contentContainerStyle={styles.container}>
      <AppCard style={styles.card}>
        <View style={styles.iconWrap}>
          <Ionicons
            name="time-outline"
            size={36}
            color={theme.colors.warning}
          />
        </View>
        <AppText variant="h2" color="textPrimary" align="center">
          {t('auth.sessionExpiredTitle')}
        </AppText>
        <AppText variant="body" color="textMuted" align="center">
          {t('auth.sessionExpiredBody')}
        </AppText>
        <AppButton
          label={t('auth.signIn')}
          onPress={logout}
          fullWidth
          size="lg"
          style={styles.button}
        />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: 'center',
  },
  card: {
    alignItems: 'center',
    gap: theme.spacing.md,
    paddingVertical: theme.spacing.xxl,
  },
  iconWrap: {
    width: 68,
    height: 68,
    borderRadius: theme.radius.full,
    backgroundColor: theme.colors.warningSurface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  button: {
    marginTop: theme.spacing.sm,
  },
});

export default SessionExpiredScreen;
