import React from 'react';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import { theme, type ColorToken } from '../../theme';
import { AppText } from './AppText';

type IoniconsName = React.ComponentProps<typeof Ionicons>['name'];

export type AppButtonVariant =
  | 'primary'
  | 'secondary'
  | 'outline'
  | 'ghost'
  | 'danger';

export type AppButtonSize = 'sm' | 'md' | 'lg';

export interface AppButtonProps {
  label: string;
  onPress: () => void;
  variant?: AppButtonVariant;
  size?: AppButtonSize;
  loading?: boolean;
  disabled?: boolean;
  fullWidth?: boolean;
  icon?: IoniconsName;
  iconPosition?: 'start' | 'end';
  style?: StyleProp<ViewStyle>;
  accessibilityLabel?: string;
}

const TEXT_COLOR_BY_VARIANT: Record<AppButtonVariant, ColorToken> = {
  primary: 'textOnPrimary',
  secondary: 'textPrimary',
  outline: 'primary',
  ghost: 'textSecondary',
  danger: 'textPrimary',
};

const HEIGHT_BY_SIZE: Record<AppButtonSize, number> = {
  sm: theme.layout.buttonHeightSm,
  md: theme.layout.buttonHeightMd,
  lg: theme.layout.buttonHeightLg,
};

const ICON_SIZE_BY_SIZE: Record<AppButtonSize, number> = {
  sm: 16,
  md: 18,
  lg: 20,
};

export const AppButton = ({
  label,
  onPress,
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled = false,
  fullWidth = false,
  icon,
  iconPosition = 'start',
  style,
  accessibilityLabel,
}: AppButtonProps) => {
  const isDisabled = disabled || loading;
  const textColor = TEXT_COLOR_BY_VARIANT[variant];
  const iconColor = theme.colors[textColor];
  const iconSize = ICON_SIZE_BY_SIZE[size];

  return (
    <Pressable
      onPress={onPress}
      disabled={isDisabled}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityState={{ disabled: isDisabled, busy: loading }}
      style={({ pressed }) => [
        styles.base,
        styles[variant],
        { minHeight: HEIGHT_BY_SIZE[size] },
        size === 'sm' ? styles.paddingSm : styles.paddingMd,
        fullWidth ? styles.fullWidth : null,
        pressed && !isDisabled ? styles.pressed : null,
        isDisabled ? styles.disabled : null,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator size="small" color={iconColor} />
      ) : (
        <View style={styles.content}>
          {icon && iconPosition === 'start' ? (
            <Ionicons name={icon} size={iconSize} color={iconColor} />
          ) : null}
          <AppText
            variant={size === 'sm' ? 'label' : 'button'}
            color={textColor}
            numberOfLines={1}
          >
            {label}
          </AppText>
          {icon && iconPosition === 'end' ? (
            <Ionicons name={icon} size={iconSize} color={iconColor} />
          ) : null}
        </View>
      )}
    </Pressable>
  );
};

const styles = StyleSheet.create({
  base: {
    borderRadius: theme.radius.md,
    justifyContent: 'center',
    alignItems: 'center',
    flexDirection: 'row',
    borderWidth: 1,
    borderColor: theme.colors.transparent,
  },
  content: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: theme.spacing.sm,
  },
  paddingSm: {
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.xs,
  },
  paddingMd: {
    paddingHorizontal: theme.spacing.xl,
    paddingVertical: theme.spacing.sm,
  },
  fullWidth: {
    width: '100%',
  },
  primary: {
    backgroundColor: theme.colors.primary,
    borderColor: theme.colors.primary,
  },
  secondary: {
    backgroundColor: theme.colors.secondarySurface,
    borderColor: theme.colors.border,
  },
  outline: {
    backgroundColor: theme.colors.transparent,
    borderColor: theme.colors.primary,
  },
  ghost: {
    backgroundColor: theme.colors.transparent,
    borderColor: theme.colors.transparent,
  },
  danger: {
    backgroundColor: theme.colors.error,
    borderColor: theme.colors.error,
  },
  pressed: {
    opacity: 0.84,
  },
  disabled: {
    opacity: 0.5,
  },
});
