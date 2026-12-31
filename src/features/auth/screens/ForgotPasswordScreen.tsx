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

const ForgotPasswordScreen = ({
  navigation,
}: AuthStackScreenProps<'ForgotPassword'>) => {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async () => {
    if (!email.trim()) {
      setError(t('auth.validationRequired'));
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const response = await authService.forgotPassword(email.trim());
      setMessage(t('auth.resetSentMessage'));
      if (response.dev_token) {
        navigation.navigate('ResetPassword', {
          email: email.trim(),
          devToken: response.dev_token,
        });
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('auth.forgotTitle')}
        subtitle={t('auth.forgotSubtitle')}
        showBack
        onBackPress={() => navigation.goBack()}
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

        {error ? (
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        ) : null}

        {message ? (
          <AppText variant="caption" color="success" autoAlign>
            {message}
          </AppText>
        ) : null}

        <AppButton
          label={t('auth.sendResetLink')}
          onPress={handleSubmit}
          loading={isLoading}
          fullWidth
          size="lg"
        />

        <AppButton
          label={t('auth.haveResetToken')}
          onPress={() => navigation.navigate('ResetPassword', { email })}
          variant="ghost"
          size="sm"
        />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.md,
  },
});

export default ForgotPasswordScreen;
