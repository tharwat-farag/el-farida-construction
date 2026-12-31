import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import {
  AppButton,
  AppCard,
  AppInput,
  AppText,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { AuthStackScreenProps } from '../../../navigation/types';
import { isBackendConfigured } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const LoginScreen = ({ navigation }: AuthStackScreenProps<'Login'>) => {
  const { t, language, toggleLanguage } = useTranslation();
  const login = useAppStore(state => state.login);
  const isAuthBusy = useAppStore(state => state.isAuthBusy);
  const authError = useAppStore(state => state.authError);
  const authErrorCode = useAppStore(state => state.authErrorCode);
  const authErrorStatus = useAppStore(state => state.authErrorStatus);
  const clearAuthError = useAppStore(state => state.clearAuthError);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  const backendReady = isBackendConfigured();

  const resolveLoginError = (): string | null => {
    if (localError) {
      return localError;
    }
    if (!authError) {
      return null;
    }
    const lowerMsg = authError.toLowerCase();
    if (authErrorCode === 'BACKEND_NOT_CONFIGURED') {
      return t('auth.errorBackendNotConfigured');
    }
    if (authErrorCode === 'TIMEOUT' || authErrorStatus === 408) {
      return t('auth.errorTimeout');
    }
    if (authErrorCode === 'CONNECTION_REFUSED') {
      return t('auth.errorConnectionRefused');
    }
    if (authErrorCode === 'NETWORK_ERROR' || authErrorStatus === 0) {
      return t('auth.errorBackendUnavailable');
    }
    if (authErrorStatus === 401 || authErrorCode === 'UNAUTHORIZED') {
      return t('auth.errorInvalidCredentials');
    }
    if (authErrorStatus === 403 || authErrorCode === 'FORBIDDEN') {
      if (lowerMsg.includes('disabled') || lowerMsg.includes('inactive') || lowerMsg.includes('locked')) {
        return t('auth.errorAccountDisabled');
      }
      return t('auth.errorForbidden');
    }
    if (authErrorStatus === 423 || lowerMsg.includes('locked') || lowerMsg.includes('disabled')) {
      return t('auth.errorAccountDisabled');
    }
    if (
      authErrorCode === 'SERVER_ERROR' ||
      (authErrorStatus !== null && authErrorStatus >= 500)
    ) {
      return t('auth.errorServer');
    }
    return authError;
  };

  const displayError = resolveLoginError();

  const handleSubmit = async () => {
    clearAuthError();
    if (!email.trim() || !password) {
      setLocalError(t('auth.validationRequired'));
      return;
    }
    setLocalError(null);
    try {
      await login(email.trim(), password);
    } catch {
      // Error surfaced via store authError
    }
  };

  return (
    <ScreenContainer scrollable contentContainerStyle={styles.container}>
      <View style={styles.topBar}>
        <AppButton
          label={language === 'en' ? t('settings.arabic') : t('settings.english')}
          onPress={toggleLanguage}
          variant="secondary"
          size="sm"
          icon="language-outline"
        />
      </View>

      <View style={styles.headerBlock}>
        <View style={styles.logoMark}>
          <Ionicons
            name="business-outline"
            size={34}
            color={theme.colors.primary}
          />
        </View>
        <AppText variant="display" color="textPrimary" align="center">
          {t('brand.name')}
        </AppText>
        <AppText variant="overline" color="primary" align="center">
          {t('brand.subtitle')}
        </AppText>
        <AppText
          variant="label"
          color="textMuted"
          align="center"
          style={styles.subtitle}
        >
          {t('auth.loginSubtitle')}
        </AppText>
      </View>

      {!backendReady ? (
        <AppCard variant="secondary" style={styles.infoBanner}>
          <Ionicons
            name="information-circle-outline"
            size={18}
            color={theme.colors.warning}
          />
          <AppText variant="caption" color="warning" autoAlign style={styles.flex}>
            {t('auth.backendNotConfiguredHint')}
          </AppText>
        </AppCard>
      ) : null}

      <AppCard style={styles.formCard}>
        <AppInput
          label={t('auth.email')}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
          leftIcon="mail-outline"
          placeholder="name@company.com"
        />

        <AppInput
          label={t('auth.password')}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          leftIcon="lock-closed-outline"
          placeholder="••••••••"
        />

        {displayError ? (
          <AppText variant="caption" color="error" autoAlign>
            {displayError}
          </AppText>
        ) : null}

        <AppButton
          label={t('auth.signIn')}
          onPress={handleSubmit}
          loading={isAuthBusy}
          fullWidth
          size="lg"
          style={styles.submitBtn}
        />

        <AppButton
          label={t('auth.forgotPasswordLink')}
          onPress={() => navigation.navigate('ForgotPassword')}
          variant="ghost"
          size="sm"
        />
      </AppCard>

      <View style={styles.footerRow}>
        <AppText variant="caption" color="textMuted">
          {t('auth.noAccount')}
        </AppText>
        <AppButton
          label={t('auth.signUp')}
          onPress={() => navigation.navigate('Register')}
          variant="ghost"
          size="sm"
        />
      </View>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  container: {
    flexGrow: 1,
    justifyContent: 'center',
    gap: theme.spacing.lg,
  },
  topBar: {
    alignItems: 'flex-end',
  },
  headerBlock: {
    alignItems: 'center',
    gap: theme.spacing.xs,
  },
  logoMark: {
    width: 68,
    height: 68,
    borderRadius: theme.radius.xl,
    backgroundColor: theme.colors.primarySurface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: theme.spacing.sm,
  },
  subtitle: {
    marginTop: theme.spacing.xs,
  },
  infoBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
  },
  flex: {
    flex: 1,
  },
  formCard: {
    gap: theme.spacing.md,
  },
  submitBtn: {
    marginTop: theme.spacing.xs,
  },
  footerRow: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    gap: theme.spacing.xs,
  },
});

export default LoginScreen;
