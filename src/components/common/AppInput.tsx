import React, { useState } from 'react';
import {
  StyleSheet,
  TextInput,
  View,
  type StyleProp,
  type TextInputProps,
  type ViewStyle,
} from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import { useTranslation } from '../../hooks';
import { theme } from '../../theme';
import { AppText } from './AppText';

type IoniconsName = React.ComponentProps<typeof Ionicons>['name'];

export interface AppInputProps extends TextInputProps {
  label?: string;
  helperText?: string;
  error?: string;
  leftIcon?: IoniconsName;
  rightIcon?: IoniconsName;
  containerStyle?: StyleProp<ViewStyle>;
}

export const AppInput = ({
  label,
  helperText,
  error,
  leftIcon,
  rightIcon,
  containerStyle,
  style,
  onFocus,
  onBlur,
  ...rest
}: AppInputProps) => {
  const { isRTL } = useTranslation();
  const [isFocused, setIsFocused] = useState(false);

  const hasError = Boolean(error);

  return (
    <View style={[styles.container, containerStyle]}>
      {label ? (
        <AppText variant="label" color="textSecondary" autoAlign>
          {label}
        </AppText>
      ) : null}

      <View
        style={[
          styles.inputWrapper,
          isFocused ? styles.focused : null,
          hasError ? styles.errorBorder : null,
        ]}
      >
        {leftIcon ? (
          <Ionicons
            name={leftIcon}
            size={18}
            color={hasError ? theme.colors.error : theme.colors.textMuted}
          />
        ) : null}

        <TextInput
          placeholderTextColor={theme.colors.textMuted}
          style={[
            styles.input,
            isRTL ? styles.inputRtl : styles.inputLtr,
            style,
          ]}
          onFocus={event => {
            setIsFocused(true);
            onFocus?.(event);
          }}
          onBlur={event => {
            setIsFocused(false);
            onBlur?.(event);
          }}
          {...rest}
        />

        {rightIcon ? (
          <Ionicons
            name={rightIcon}
            size={18}
            color={hasError ? theme.colors.error : theme.colors.textMuted}
          />
        ) : null}
      </View>

      {error ? (
        <AppText variant="caption" color="error" autoAlign>
          {error}
        </AppText>
      ) : helperText ? (
        <AppText variant="caption" color="textMuted" autoAlign>
          {helperText}
        </AppText>
      ) : null}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    gap: theme.spacing.xs,
  },
  inputWrapper: {
    minHeight: theme.layout.inputHeight,
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
    paddingHorizontal: theme.spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
  },
  focused: {
    borderColor: theme.colors.borderFocused,
  },
  errorBorder: {
    borderColor: theme.colors.error,
  },
  input: {
    flex: 1,
    color: theme.colors.textPrimary,
    fontSize: theme.fontSizes.md,
    paddingVertical: theme.spacing.sm,
  },
  inputLtr: {
    textAlign: 'left',
    writingDirection: 'ltr',
  },
  inputRtl: {
    textAlign: 'right',
    writingDirection: 'rtl',
  },
});
