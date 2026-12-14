import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';

const MACRO_REFERENCE_MAX = {
  protein: 25,
  carbs: 60,
  fat: 25,
  fibre: 12,
};

function MacroBarRow({ label, value, unit = 'g', maxRef, barColor }) {
  const { theme } = useTheme();
  const numeric = typeof value === 'number' && !Number.isNaN(value) ? value : 0;
  const pct = Math.min(100, Math.max(4, Math.round((numeric / maxRef) * 100)));

  return (
    <View style={styles.macroRow}>
      <View style={styles.macroHeader}>
        <Text style={[styles.macroLabel, { color: theme.textSecondary }]}>
          {label}
        </Text>
        <Text style={[styles.macroValue, { color: theme.headingStrong }]}>
          {numeric.toFixed(1)} {unit}
        </Text>
      </View>
      <View style={[styles.track, { backgroundColor: theme.barTrack }]}>
        <View
          style={[
            styles.fill,
            { width: `${pct}%`, backgroundColor: barColor },
          ]}
        />
      </View>
    </View>
  );
}

/**
 * Displays per-100g calories & macronutrients in a calm, high-contrast card.
 */
export function NutritionCard({ nutrition, isDemo = true }) {
  const { theme } = useTheme();

  if (!nutrition) {
    return null;
  }

  const kcal = Number(nutrition.calories_kcal_per_100g ?? 0);
  const protein = Number(nutrition.protein_g_per_100g ?? 0);
  const carbs = Number(nutrition.carbohydrates_g_per_100g ?? 0);
  const fat = Number(nutrition.fat_g_per_100g ?? 0);
  const fibre = Number(nutrition.fibre_g_per_100g ?? 0);

  // Subtle circular indicator scaled against a 350 kcal/100g dish reference
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const progress = Math.min(0.95, Math.max(0.08, kcal / 350));
  const strokeDasharray = `${Math.round(circumference * progress)} ${Math.round(circumference)}`;

  return (
    <View
      style={[
        styles.card,
        {
          backgroundColor: theme.surface,
          borderColor: theme.border,
          shadowColor: theme.shadowColor,
        },
      ]}
    >
      <View style={styles.topHeader}>
        <Text style={[styles.eyebrow, { color: theme.textMuted }]}>
          NUTRITION PER 100 G
        </Text>
        <View
          style={[
            styles.unitPill,
            { backgroundColor: theme.surfaceSecondary },
          ]}
        >
          <Text style={[styles.unitPillText, { color: theme.heading }]}>
            {isDemo ? 'Illustrative' : 'Sourced'}
          </Text>
        </View>
      </View>

      <View style={styles.summaryRow}>
        <View style={styles.ringWrap}>
          <Svg width={108} height={108} viewBox="0 0 108 108">
            <Circle
              cx="54"
              cy="54"
              r={radius}
              fill="none"
              stroke={theme.barTrack}
              strokeWidth="10"
            />
            <Circle
              cx="54"
              cy="54"
              r={radius}
              fill="none"
              stroke={theme.isDark ? '#5AA07E' : theme.primary}
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={strokeDasharray}
              transform="rotate(-90 54 54)"
            />
          </Svg>
          <View style={styles.ringCenter}>
            <Text style={[styles.kcalValue, { color: theme.headingStrong }]}>
              {Math.round(kcal)}
            </Text>
            <Text style={[styles.kcalLabel, { color: theme.textMuted }]}>
              kcal / 100g
            </Text>
          </View>
        </View>

        <View style={styles.barsCol}>
          <MacroBarRow
            label="PROTEIN"
            value={protein}
            maxRef={MACRO_REFERENCE_MAX.protein}
            barColor={theme.proteinBar}
          />
          <MacroBarRow
            label="CARBOHYDRATES"
            value={carbs}
            maxRef={MACRO_REFERENCE_MAX.carbs}
            barColor={theme.carbsBar}
          />
          <MacroBarRow
            label="FAT"
            value={fat}
            maxRef={MACRO_REFERENCE_MAX.fat}
            barColor={theme.fatBar}
          />
          <MacroBarRow
            label="FIBRE"
            value={fibre}
            maxRef={MACRO_REFERENCE_MAX.fibre}
            barColor={theme.fibreBar}
          />
        </View>
      </View>

      {nutrition.data_source ? (
        <View style={[styles.sourceBox, { borderTopColor: theme.border }]}>
          <Text style={[styles.sourceText, { color: theme.textMuted }]}>
            Source: {nutrition.data_source}
          </Text>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: RADII.xl,
    padding: 18,
    borderWidth: 1,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 2,
  },
  topHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 14,
  },
  eyebrow: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 1.1,
  },
  unitPill: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADII.pill,
  },
  unitPillText: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    fontWeight: '600',
  },
  summaryRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 16,
  },
  ringWrap: {
    width: 108,
    height: 108,
    alignItems: 'center',
    justifyContent: 'center',
  },
  ringCenter: {
    position: 'absolute',
    alignItems: 'center',
  },
  kcalValue: {
    fontFamily: FONT_SERIF,
    fontSize: 22,
    fontWeight: '700',
  },
  kcalLabel: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    marginTop: 1,
  },
  barsCol: {
    flex: 1,
    gap: 9,
  },
  macroRow: {
    gap: 4,
  },
  macroHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'baseline',
  },
  macroLabel: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.7,
  },
  macroValue: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '700',
  },
  track: {
    height: 6,
    borderRadius: 3,
    overflow: 'hidden',
  },
  fill: {
    height: '100%',
    borderRadius: 3,
  },
  sourceBox: {
    marginTop: 14,
    paddingTop: 10,
    borderTopWidth: 1,
  },
  sourceText: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    lineHeight: 16,
  },
});
