import React from 'react';
import {
  Pressable,
  StyleSheet,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import { theme } from '../../theme';

export type AppCardVariant = 'default' | 'secondary' | 'outlined';

export interface AppCardProps {
  children: React.ReactNode;
  variant?: AppCardVariant;
  padded?: boolean;
  onPress?: () => void;
  style?: StyleProp<ViewStyle>;
}

export const AppCard = ({
  children,
  variant = 'default',
  padded = true,
  onPress,
  style,
}: AppCardProps) => {
  const cardStyle = [
    styles.base,
    styles[variant],
    padded ? styles.padded : null,
    style,
  ];

  if (onPress) {
    return (
      <Pressable
        onPress={onPress}
        accessibilityRole="button"
        style={({ pressed }) => [...cardStyle, pressed ? styles.pressed : null]}
      >
        {children}
      </Pressable>
    );
  }

  return <View style={cardStyle}>{children}</View>;
};

const styles = StyleSheet.create({
  base: {
    borderRadius: theme.radius.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
    ...theme.shadows.sm,
  },
  padded: {
    padding: theme.layout.cardPadding,
  },
  default: {
    backgroundColor: theme.colors.surface,
  },
  secondary: {
    backgroundColor: theme.colors.secondarySurface,
  },
  outlined: {
    backgroundColor: theme.colors.transparent,
  },
  pressed: {
    opacity: 0.88,
  },
});
