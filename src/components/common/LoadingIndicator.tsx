import React from 'react';
import {
  ActivityIndicator,
  StyleSheet,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import { useTranslation } from '../../hooks';
import { theme } from '../../theme';
import { AppText } from './AppText';

export interface LoadingIndicatorProps {
  message?: string;
  fullScreen?: boolean;
  size?: 'small' | 'large';
  style?: StyleProp<ViewStyle>;
}

export const LoadingIndicator = ({
  message,
  fullScreen = false,
  size = 'large',
  style,
}: LoadingIndicatorProps) => {
  const { t } = useTranslation();

  return (
    <View
      style={[styles.container, fullScreen ? styles.fullScreen : null, style]}
    >
      <ActivityIndicator size={size} color={theme.colors.primary} />
      <AppText variant="label" color="textMuted">
        {message ?? t('common.loading')}
      </AppText>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    justifyContent: 'center',
    alignItems: 'center',
    padding: theme.spacing.xl,
    gap: theme.spacing.md,
  },
  fullScreen: {
    flex: 1,
    backgroundColor: theme.colors.background,
  },
});
