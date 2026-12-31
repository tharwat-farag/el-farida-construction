export const spacing = {
  none: 0,
  xxs: 2,
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
  huge: 40,
} as const;

export const layoutSpacing = {
  screenHorizontal: spacing.lg,
  screenVertical: spacing.lg,
  cardPadding: spacing.lg,
  sectionGap: spacing.xl,
  itemGap: spacing.md,
  inputHeight: 48,
  buttonHeightSm: 38,
  buttonHeightMd: 48,
  buttonHeightLg: 54,
  headerHeight: 56,
  tabBarHeight: 64,
} as const;

export type SpacingToken = keyof typeof spacing;
