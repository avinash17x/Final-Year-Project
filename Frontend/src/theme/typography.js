import { Platform } from 'react-native';

/**
 * Editorial + clean sans typography scale matching the NutriGoa mockups.
 */
export const FONT_SERIF = Platform.select({
  ios: 'Georgia',
  android: 'serif',
  default: 'Georgia, serif',
});

export const FONT_SANS = Platform.select({
  ios: 'System',
  android: 'sans-serif',
  default: 'system-ui, -apple-system, sans-serif',
});

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
};

export const RADII = {
  sm: 10,
  md: 14,
  lg: 18,
  xl: 22,
  pill: 999,
};
