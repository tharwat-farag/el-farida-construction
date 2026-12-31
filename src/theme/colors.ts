export const colors = {
  // Brand Core Palette
  background: '#0B172A',
  surface: '#111F33',
  secondarySurface: '#1B2B42',
  primary: '#19B5A5',
  primaryDark: '#128C82',

  // Text
  textPrimary: '#FFFFFF',
  textSecondary: '#CBD5E1',
  textMuted: '#94A3B8',
  textOnPrimary: '#0B172A',

  // Borders & Dividers
  border: '#24364D',
  borderFocused: '#19B5A5',

  // Semantic Status Colors
  success: '#10B981',
  successSurface: 'rgba(16, 185, 129, 0.14)',
  warning: '#F59E0B',
  warningSurface: 'rgba(245, 158, 11, 0.14)',
  error: '#EF4444',
  errorSurface: 'rgba(239, 68, 68, 0.14)',
  info: '#38BDF8',
  infoSurface: 'rgba(56, 189, 248, 0.14)',

  // Accent Overlays
  primarySurface: 'rgba(25, 181, 165, 0.14)',
  overlay: 'rgba(11, 23, 42, 0.72)',
  transparent: 'transparent',
} as const;

export type ThemeColors = typeof colors;
export type ColorToken = keyof ThemeColors;
