import React from 'react';
import { StyleSheet, Text, type TextProps, type TextStyle } from 'react-native';

import { useTranslation } from '../../hooks';
import {
  theme,
  type ColorToken,
  type TypographyVariant,
} from '../../theme';

export interface AppTextProps extends TextProps {
  variant?: TypographyVariant;
  color?: ColorToken;
  align?: TextStyle['textAlign'];
  autoAlign?: boolean;
}

export const AppText = ({
  variant = 'body',
  color = 'textPrimary',
  align,
  autoAlign = false,
  style,
  children,
  ...rest
}: AppTextProps) => {
  const { isRTL } = useTranslation();

  const resolvedAlign: TextStyle['textAlign'] | undefined =
    align ?? (autoAlign ? (isRTL ? 'right' : 'left') : undefined);

  return (
    <Text
      style={[
        styles.base,
        theme.typography[variant],
        isRTL ? styles.rtl : styles.ltr,
        { color: theme.colors[color] },
        resolvedAlign ? { textAlign: resolvedAlign } : null,
        style,
      ]}
      {...rest}
    >
      {children}
    </Text>
  );
};

const styles = StyleSheet.create({
  base: {
    color: theme.colors.textPrimary,
  },
  ltr: {
    writingDirection: 'ltr',
  },
  rtl: {
    writingDirection: 'rtl',
  },
});
