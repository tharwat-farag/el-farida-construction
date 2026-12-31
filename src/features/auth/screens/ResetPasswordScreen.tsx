import React, { useState } from 'react';
import { StyleSheet } from 'react-native';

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
import { ApiError, authService } from '../../../services/api';
import { theme } from '../../../theme';

const ResetPasswordScreen = ({
  navigation,
  route,
}: AuthStackScreenProps<'ResetPassword'>) => {
  const { t } = useTranslation();
  const [token, setToken] = useState(route.params?.devToken ?? '');
  const [newPassword, setNewPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleReset = async () => {
    if (!token.trim() || !newPassword) {
      setError(t('auth.validationRequired'));
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      await authService.resetPassword(token.trim(), newPassword);
      setSuccess(t('auth.resetSuccessMessage'));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('auth.resetTitle')}
        subtitle={t('auth.resetSubtitle')}
        showBack
        onBackPress={() => navigation.goBack()}
      />

      <AppCard style={styles.card}>
        <AppInput
          label={t('auth.resetToken')}
          value={token}
          onChangeText={setToken}
          autoCapitalize="none"
          autoCorrect={false}
          leftIcon="key-outline"
        />

        <AppInput
          label={t('auth.newPassword')}
          value={newPassword}
          onChangeText={setNewPassword}
          secureTextEntry
          leftIcon="lock-closed-outline"
          helperText={t('auth.passwordRule')}
        />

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
          label={t('auth.resetPasswordBtn')}
          onPress={handleReset}
          loading={isLoading}
          fullWidth
          size="lg"
        />

        {success ? (
          <AppButton
            label={t('auth.signIn')}
            onPress={() => navigation.navigate('Login')}
            variant="outline"
            fullWidth
          />
        ) : null}
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.md,
  },
});

export default ResetPasswordScreen;
