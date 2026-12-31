import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { AuthStackScreenProps } from '../../../navigation/types';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const RegisterScreen = ({ navigation }: AuthStackScreenProps<'Register'>) => {
  const { t } = useTranslation();
  const register = useAppStore(state => state.register);
  const isAuthBusy = useAppStore(state => state.isAuthBusy);
  const authError = useAppStore(state => state.authError);
  const clearAuthError = useAppStore(state => state.clearAuthError);

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  const displayError = localError ?? authError;

  const handleRegister = async () => {
    clearAuthError();
    if (!fullName.trim() || !email.trim() || !password) {
      setLocalError(t('auth.validationRequired'));
      return;
    }
    setLocalError(null);
    try {
      await register(fullName.trim(), email.trim(), password);
    } catch {
      // surfaced via store
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('auth.registerTitle')}
        subtitle={t('auth.registerSubtitle')}
        showBack
        onBackPress={() => navigation.goBack()}
      />

      <AppCard style={styles.card}>
        <AppInput
          label={t('auth.fullName')}
          value={fullName}
          onChangeText={setFullName}
          leftIcon="person-outline"
        />

        <AppInput
          label={t('auth.email')}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
          leftIcon="mail-outline"
        />

        <AppInput
          label={t('auth.password')}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          leftIcon="lock-closed-outline"
          helperText={t('auth.passwordRule')}
        />

        {displayError ? (
          <AppText variant="caption" color="error" autoAlign>
            {displayError}
          </AppText>
        ) : null}

        <AppButton
          label={t('auth.signUp')}
          onPress={handleRegister}
          loading={isAuthBusy}
          fullWidth
          size="lg"
        />
      </AppCard>

      <View style={styles.footer}>
        <AppText variant="caption" color="textMuted">
          {t('auth.haveAccount')}
        </AppText>
        <AppButton
          label={t('auth.signIn')}
          onPress={() => navigation.navigate('Login')}
          variant="ghost"
          size="sm"
        />
      </View>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.md,
  },
  footer: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    marginTop: theme.spacing.lg,
    gap: theme.spacing.xs,
  },
});

export default RegisterScreen;
