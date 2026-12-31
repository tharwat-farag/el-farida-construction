import React from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import { theme } from '../../theme';
import { AppButton } from './AppButton';
import { AppText } from './AppText';

type IoniconsName = React.ComponentProps<typeof Ionicons>['name'];

export interface EmptyStateProps {
  icon?: IoniconsName;
  title: string;
  message?: string;
  actionLabel?: string;
  onActionPress?: () => void;
  style?: StyleProp<ViewStyle>;
}

export const EmptyState = ({
  icon = 'layers-outline',
  title,
  message,
  actionLabel,
  onActionPress,
  style,
}: EmptyStateProps) => {
  return (
    <View style={[styles.container, style]}>
      <View style={styles.iconCircle}>
        <Ionicons name={icon} size={32} color={theme.colors.primary} />
      </View>

      <AppText variant="title" color="textPrimary" align="center">
        {title}
      </AppText>

      {message ? (
        <AppText
          variant="body"
          color="textMuted"
          align="center"
          style={styles.message}
        >
          {message}
        </AppText>
      ) : null}

      {actionLabel && onActionPress ? (
        <AppButton
          label={actionLabel}
          onPress={onActionPress}
          variant="outline"
          size="sm"
          style={styles.action}
        />
      ) : null}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: theme.spacing.xxxl,
    paddingHorizontal: theme.spacing.xl,
    gap: theme.spacing.sm,
  },
  iconCircle: {
    width: 68,
    height: 68,
    borderRadius: theme.radius.full,
    backgroundColor: theme.colors.primarySurface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: theme.spacing.xs,
  },
  message: {
    maxWidth: 300,
  },
  action: {
    marginTop: theme.spacing.sm,
  },
});
