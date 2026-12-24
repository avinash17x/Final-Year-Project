import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';

/**
 * NutriGoa leaf emblem matching the brand SVG mockup.
 */
export function BrandMark({ size = 38 }) {
  const { theme } = useTheme();
  return (
    <Svg width={size} height={size} viewBox="0 0 40 40">
      <Circle cx="20" cy="20" r="19" fill={theme.logo} />
      <Path
        d="M11 23c10-15 20-11 19-11-1 10-7 18-19 11Z"
        fill={theme.leaf}
      />
      <Path
        d="M13 22c5-4 10-6 14-8"
        stroke={theme.logo}
        strokeWidth="1.6"
        strokeLinecap="round"
        fill="none"
      />
    </Svg>
  );
}

/**
 * Header brand lockup with leaf mark and serif wordmark.
 */
export function BrandHeader({ rightSlot }) {
  const { theme } = useTheme();

  return (
    <View style={styles.headerRow}>
      <View style={styles.brandGroup}>
        <BrandMark size={38} />
        <View>
          <Text style={[styles.wordmark, { color: theme.heading }]}>
            NutriGoa
          </Text>
          <Text style={[styles.tagline, { color: theme.textMuted }]}>
            Per-100g dish guide
          </Text>
        </View>
      </View>
      {rightSlot}
    </View>
  );
}

/**
 * Explicit badge distinguishing Demo/Illustrative mode from Live Backend mode.
 */
export function ModeBadge({ isDemo = true, compact = false }) {
  const { theme } = useTheme();

  return (
    <View
      style={[
        styles.badge,
        compact && styles.badgeCompact,
        {
          backgroundColor: isDemo ? theme.accentSoft : theme.statusSuccessSoft,
          borderColor: isDemo ? theme.accent : theme.borderStrong,
        },
      ]}
      accessibilityRole="text"
      accessibilityLabel={
        isDemo
          ? 'Demo Mode: Illustrative placeholder data'
          : 'Live API: Backend data'
      }
    >
      <View
        style={[
          styles.dot,
          { backgroundColor: isDemo ? theme.accent : theme.statusSuccess },
        ]}
      />
      <Text
        style={[
          styles.badgeText,
          { color: isDemo ? theme.accentText : theme.statusSuccess },
        ]}
      >
        {isDemo
          ? compact
            ? 'DEMO DATA'
            : 'DEMO MODE · ILLUSTRATIVE DATA'
          : compact
            ? 'LIVE API'
            : 'LIVE API · BACKEND'}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 16,
  },
  brandGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  wordmark: {
    fontFamily: FONT_SERIF,
    fontSize: 22,
    fontWeight: '700',
    letterSpacing: -0.3,
  },
  tagline: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    letterSpacing: 0.4,
    marginTop: -1,
  },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.pill,
    borderWidth: 1,
    gap: 6,
  },
  badgeCompact: {
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  badgeText: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.7,
  },
});
