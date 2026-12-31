import React, { createContext, useContext } from 'react';
import {
  Pressable,
  StyleSheet,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';
import { NavigationContext } from '@react-navigation/native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import { useTranslation } from '../../hooks';
import { theme } from '../../theme';
import { AppText } from '../common/AppText';

const FallbackNavContext = createContext<
  { canGoBack?: () => boolean; goBack?: () => void } | undefined
>(undefined);

export interface AppHeaderProps {
  title: string;
  subtitle?: string;
  showBack?: boolean;
  onBackPress?: () => void;
  rightAction?: React.ReactNode;
  style?: StyleProp<ViewStyle>;
}

export const AppHeader = ({
  title,
  subtitle,
  showBack,
  onBackPress,
  rightAction,
  style,
}: AppHeaderProps) => {
  const { isRTL, t } = useTranslation();
  const navigation = useContext(NavigationContext ?? FallbackNavContext);
  const canGoBack =
    typeof navigation?.canGoBack === 'function' ? navigation.canGoBack() : false;
  const shouldShowBack =
    showBack === false
      ? false
      : Boolean(showBack || onBackPress || canGoBack);
  const handleBack = () => {
    if (onBackPress) {
      onBackPress();
    } else if (canGoBack && typeof navigation?.goBack === 'function') {
      navigation.goBack();
    }
  };

  return (
    <View style={[styles.container, style]}>
      <View style={styles.leftGroup}>
        {shouldShowBack ? (
          <Pressable
            onPress={handleBack}
            accessibilityRole="button"
            accessibilityLabel={t('common.back')}
            hitSlop={8}
            style={({ pressed }) => [
              styles.backButton,
              pressed ? styles.pressed : null,
            ]}
          >
            <Ionicons
              name={isRTL ? 'chevron-forward' : 'chevron-back'}
              size={22}
              color={theme.colors.textPrimary}
            />
          </Pressable>
        ) : null}

        <View style={styles.titleBlock}>
          <AppText variant="h2" color="textPrimary" autoAlign numberOfLines={1}>
            {title}
          </AppText>
          {subtitle ? (
            <AppText
              variant="caption"
              color="textMuted"
              autoAlign
              numberOfLines={1}
            >
              {subtitle}
            </AppText>
          ) : null}
        </View>
      </View>

      {rightAction ? <View style={styles.rightSlot}>{rightAction}</View> : null}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    minHeight: theme.layout.headerHeight,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: theme.spacing.md,
    marginBottom: theme.spacing.lg,
  },
  leftGroup: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
  },
  titleBlock: {
    flex: 1,
    gap: theme.spacing.xxs,
  },
  backButton: {
    width: 38,
    height: 38,
    borderRadius: theme.radius.md,
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  rightSlot: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
  },
  pressed: {
    opacity: 0.78,
  },
});
