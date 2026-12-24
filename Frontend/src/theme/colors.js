// NutriGoa | Sage, Graphite and Coral
export const PALETTE = {
  deepLeafyGreen: '#116344',
  softSage: '#CFE4D7',
  warmCream: '#FFFFFF',
  mutedCoral: '#D98268',
  charcoal: '#182D24',
};

export const LIGHT_THEME = {
  mode: 'light',
  isDark: false,
  ...PALETTE,

  background: '#E4EFE8',
  surface: '#FFFFFF',
  surfaceSecondary: '#CFE4D7',
  surfaceMuted: '#EAF3EC',
  surfaceTinted: '#EDF6EF',

  primary: '#116344',
  primaryPressed: '#094732',
  onPrimary: '#FFFFFF',

  heading: '#123D30',
  headingStrong: '#182D24',
  text: '#182D24',
  textSecondary: '#39594D',
  textMuted: '#50675B',

  accent: '#D98268',
  accentSoft: '#FBE7DF',
  accentText: '#903C27',

  border: '#D3E2D9',
  borderStrong: '#8EBCA3',
  tabBar: '#F9FCF9',
  overlay: 'rgba(39, 49, 44, 0.45)',
  shadowColor: '#182D24',

  statusSuccess: '#115538',
  statusSuccessSoft: '#D3EADD',
  statusWarning: '#834817',
  statusWarningSoft: '#FFF0DC',
  statusError: '#A92F2B',
  statusErrorSoft: '#FBE6E3',

  barTrack: '#D9E8DE',
  proteinBar: '#126446',
  carbsBar: '#D98268',
  fatBar: '#7BAB89',
  fibreBar: '#347056',

  heroStart: '#CDE9D9',
  heroEnd: '#B5DCC5',
  heroEdge: '#ABCFB9',
  heroText: '#0F392A',
  heroBody: '#284E3D',
  chip: '#E5F6EC',
  scanButton: '#116344',
  scanLabel: '#FFFFFF',
  logo: '#126446',
  leaf: '#DCF3E5',
  softSage: '#DCF3E5',

  statusBarStyle: 'dark',
};

export const DARK_THEME = {
  mode: 'dark',
  isDark: true,
  ...PALETTE,

  background: '#151719',
  surface: '#212426',
  surfaceSecondary: '#2B3031',
  surfaceMuted: '#292D2E',
  surfaceTinted: '#25292A',

  primary: '#216A4F',
  primaryPressed: '#18523C',
  onPrimary: '#FFFFFF',

  heading: '#F1F6F3',
  headingStrong: '#F6F8F7',
  text: '#E5E9E6',
  textSecondary: '#C0C9C5',
  textMuted: '#A7B4AF',

  accent: '#D98268',
  accentSoft: '#3E2925',
  accentText: '#FFA98F',

  border: '#343B3A',
  borderStrong: '#50685D',
  tabBar: '#1C1F21',
  overlay: 'rgba(7, 10, 8, 0.72)',
  shadowColor: '#000000',

  statusSuccess: '#9DE1BD',
  statusSuccessSoft: '#263C32',
  statusWarning: '#F6BA86',
  statusWarningSoft: '#382B20',
  statusError: '#FFA59D',
  statusErrorSoft: '#402323',

  barTrack: '#38413D',
  proteinBar: '#8AE6B0',
  carbsBar: '#D98268',
  fatBar: '#A6C4A6',
  fibreBar: '#62A282',

  heroStart: '#242C2A',
  heroEnd: '#263D34',
  heroEdge: '#365248',
  heroText: '#F1FCF6',
  heroBody: '#C6D9D0',
  chip: '#324C40',
  scanButton: '#91DFB6',
  scanLabel: '#112F23',
  logo: '#96E1B8',
  leaf: '#173329',
  softSage: '#96E1B8',

  statusBarStyle: 'light',
};
