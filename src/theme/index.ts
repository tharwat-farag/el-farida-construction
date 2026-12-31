import { colors } from './colors';
import { radius } from './radius';
import { shadows } from './shadows';
import { layoutSpacing, spacing } from './spacing';
import {
  fontSizes,
  fontWeights,
  letterSpacings,
  lineHeights,
  typography,
} from './typography';

export const theme = {
  colors,
  typography,
  fontSizes,
  fontWeights,
  lineHeights,
  letterSpacings,
  spacing,
  layout: layoutSpacing,
  radius,
  shadows,
} as const;

export type Theme = typeof theme;

export { colors } from './colors';
export type { ColorToken, ThemeColors } from './colors';
export { radius } from './radius';
export type { RadiusToken } from './radius';
export { shadows } from './shadows';
export type { ShadowToken } from './shadows';
export { layoutSpacing, spacing } from './spacing';
export type { SpacingToken } from './spacing';
export {
  fontSizes,
  fontWeights,
  letterSpacings,
  lineHeights,
  typography,
} from './typography';
export type { TypographyVariant } from './typography';
