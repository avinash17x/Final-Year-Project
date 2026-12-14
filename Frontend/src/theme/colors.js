/**
 * NutriGoa color tokens for Light and Dark themes.
 * Built around the core brand palette:
 * - Deep leafy green #245C45 (buttons & headings)
 * - Soft sage #DDE9DF (secondary surfaces)
 * - Warm cream #FAF7F0 (page background)
 * - Muted coral #D98268 (small accents)
 * - Charcoal #27312C (text)
 */

export const PALETTE = {
  deepLeafyGreen: '#245C45',
  softSage: '#DDE9DF',
  warmCream: '#FAF7F0',
  mutedCoral: '#D98268',
  charcoal: '#27312C',
};

export const LIGHT_THEME = {
  mode: 'light',
  isDark: false,
  ...PALETTE,

  background: '#FAF7F0',
  surface: '#FFFFFF',
  surfaceSecondary: '#DDE9DF',
  surfaceMuted: '#F2EFE6',
  surfaceTinted: '#EEF4EF',

  primary: '#245C45',
  primaryPressed: '#1B4735',
  onPrimary: '#FAF7F0',

  heading: '#245C45',
  headingStrong: '#27312C',
  text: '#27312C',
  textSecondary: '#54615A',
  textMuted: '#78847D',

  accent: '#D98268',
  accentSoft: '#F7E7E2',
  accentText: '#9E4F38',

  border: '#E4E7DF',
  borderStrong: '#CED9D0',
  tabBar: '#FFFDF9',
  overlay: 'rgba(39, 49, 44, 0.45)',
  shadowColor: '#27312C',

  statusSuccess: '#245C45',
  statusSuccessSoft: '#DDE9DF',
  statusWarning: '#B86B43',
  statusWarningSoft: '#F6EAE3',
  statusError: '#B5493E',
  statusErrorSoft: '#F7E3E1',

  barTrack: '#E9EEE7',
  proteinBar: '#245C45',
  carbsBar: '#D98268',
  fatBar: '#729476',
  fibreBar: '#98B49B',

  statusBarStyle: 'dark',
};

export const DARK_THEME = {
  mode: 'dark',
  isDark: true,
  ...PALETTE,

  background: '#131A16',
  surface: '#1C2620',
  surfaceSecondary: '#23352C',
  surfaceMuted: '#222C26',
  surfaceTinted: '#1E2D25',

  primary: '#245C45',
  primaryPressed: '#1D4B38',
  onPrimary: '#FAF7F0',

  heading: '#DDE9DF',
  headingStrong: '#FAF7F0',
  text: '#EDF2EE',
  textSecondary: '#B4C2B9',
  textMuted: '#87968D',

  accent: '#D98268',
  accentSoft: '#382722',
  accentText: '#E89D86',

  border: '#2B3831',
  borderStrong: '#384A40',
  tabBar: '#17201B',
  overlay: 'rgba(7, 10, 8, 0.72)',
  shadowColor: '#000000',

  statusSuccess: '#84BE9F',
  statusSuccessSoft: '#20382C',
  statusWarning: '#D98268',
  statusWarningSoft: '#382722',
  statusError: '#E07A70',
  statusErrorSoft: '#3B2321',

  barTrack: '#28362E',
  proteinBar: '#5AA07E',
  carbsBar: '#D98268',
  fatBar: '#8FB596',
  fibreBar: '#DDE9DF',

  statusBarStyle: 'light',
};
