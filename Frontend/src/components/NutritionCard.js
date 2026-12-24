import { ScrollInput } from '../components/ScrollSurface';

import React, { useState } from 'react';
import {
  Alert,
  Linking,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import Svg, { Circle } from 'react-native-svg';

import { useTheme } from '../theme/ThemeContext';
import {
  FONT_SANS,
  FONT_SERIF,
  RADII,
} from '../theme/typography';

import {
  DEFAULT_PORTION_GRAMS,
  MAX_PORTION_GRAMS,
  PORTION_PRESETS,
  parseNutrient,
  parsePortion,
  calculatePortionNutrition,
  formatNutrient,
  getNutrientPercentage,
} from '../utils/nutrition';

// Reference values used only for visual nutrient density indicators.
// These are not recommended daily intake targets.
const MACRO_REFERENCE_MAX = {
  protein: 25,
  carbs: 60,
  fat: 25,
  fibre: 12,
};

const CALORIE_REFERENCE_MAX = 350;

/**
 * Displays an individual macronutrient value and density bar.
 */
function MacroBarRow({
  label,
  value,
  referenceValue,
  maxRef,
  barColor,
}) {
  const { theme } = useTheme();

  const numeric = parseNutrient(value);
  const percentage = getNutrientPercentage(
    referenceValue,
    maxRef
  );

  return (
    <View style={styles.macroRow}>
      <View style={styles.macroHeader}>
        <Text
          style={[
            styles.macroLabel,
            { color: theme.textSecondary },
          ]}
        >
          {label}
        </Text>

        <Text
          style={[
            styles.macroValue,
            { color: theme.headingStrong },
          ]}
        >
          {numeric === null
            ? 'N/A'
            : `${formatNutrient(numeric)} g`}
        </Text>
      </View>

      <View
        style={[
          styles.track,
          { backgroundColor: theme.barTrack },
        ]}
      >
        {percentage > 0 && (
          <View
            style={[
              styles.fill,
              {
                width: `${percentage}%`,
                backgroundColor: barColor,
              },
            ]}
          />
        )}
      </View>
    </View>
  );
}

/**
 * Opens a nutritional reference URL safely.
 */
async function openNutritionSource(url) {
  if (
    typeof url !== 'string' ||
    !/^https?:\/\/[^\s]+$/i.test(url.trim())
  ) {
    Alert.alert(
      'Source unavailable',
      'A valid nutritional reference URL is not available.'
    );

    return;
  }

  try {
    await Linking.openURL(url.trim());
  } catch {
    Alert.alert(
      'Unable to open source',
      'Please check your connection and try again.'
    );
  }
}

/**
 * NutritionCard
 *
 * Displays estimated calories and macronutrients
 * for a user-selected portion weight.
 *
 * Features:
 * - Custom portion weight
 * - Quick portion presets
 * - Real-time nutritional calculations
 * - Input validation
 * - Missing nutrient handling
 * - Nutritional source attribution
 * - Demo and live mode support
 * - Light and dark theme support
 */
export function NutritionCard({
  nutrition,
  isDemo = true,
}) {
  const { theme } = useTheme();

  const [portionInput, setPortionInput] = useState(
    String(DEFAULT_PORTION_GRAMS)
  );

  const portionGrams = parsePortion(portionInput);
  const isValidPortion = portionGrams !== null;

  const calculated = calculatePortionNutrition(
    nutrition,
    portionGrams
  );

  // Missing nutrition state
  if (!nutrition) {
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
        <Text
          style={[
            styles.unavailableTitle,
            { color: theme.headingStrong },
          ]}
        >
          Nutrition unavailable
        </Text>

        <Text
          style={[
            styles.disclaimer,
            { color: theme.textSecondary },
          ]}
        >
          Reference nutritional information for this dish
          is not available yet.
        </Text>
      </View>
    );
  }

  const kcal = calculated?.calories_kcal ?? null;

  // Circular calorie density indicator
  const radius = 44;
  const circumference = 2 * Math.PI * radius;

  const progress =
    getNutrientPercentage(
      nutrition.calories_kcal_per_100g,
      CALORIE_REFERENCE_MAX
    ) / 100;

  const strokeDasharray =
    `${circumference * progress} ${circumference}`;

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
      {/* Card header */}
      <View style={styles.topHeader}>
        <Text
          style={[
            styles.eyebrow,
            { color: theme.textMuted },
          ]}
        >
          NUTRITION ESTIMATE
        </Text>

        <View
          style={[
            styles.unitPill,
            { backgroundColor: theme.surfaceSecondary },
          ]}
        >
          <Text
            style={[
              styles.unitPillText,
              { color: theme.heading },
            ]}
          >
            {isDemo ? 'Illustrative' : 'Reference'}
          </Text>
        </View>
      </View>

      {/* Portion size calculator */}
      <View style={styles.portionSection}>
        <Text
          style={[
            styles.portionLabel,
            { color: theme.headingStrong },
          ]}
        >
          Portion size
        </Text>

        {/* Custom portion input */}
        <View
          style={[
            styles.portionInputWrap,
            {
              backgroundColor: theme.surfaceSecondary,
              borderColor: isValidPortion
                ? theme.border
                : theme.statusError,
            },
          ]}
        >
          <ScrollInput
            value={portionInput}
            onChangeText={setPortionInput}
            keyboardType="decimal-pad"
            maxLength={8}
            placeholder="100"
            placeholderTextColor={theme.textMuted}
            accessibilityLabel="Portion weight in grams"
            selectTextOnFocus
            style={[
              styles.portionInput,
              { color: theme.headingStrong },
            ]}
          />

          <Text
            style={[
              styles.portionUnit,
              { color: theme.textMuted },
            ]}
          >
            grams
          </Text>
        </View>

        {/* Quick portion presets */}
        <View style={styles.presetsRow}>
          {PORTION_PRESETS.map((grams) => {
            const active = portionGrams === grams;

            return (
              <Pressable
                key={grams}
                onPress={() =>
                  setPortionInput(String(grams))
                }
                accessibilityRole="button"
                accessibilityLabel={`Select ${grams} grams`}
                accessibilityState={{
                  selected: active,
                }}
                style={[
                  styles.presetButton,
                  {
                    backgroundColor: active
                      ? theme.primary
                      : theme.surfaceSecondary,

                    borderColor: active
                      ? theme.primary
                      : theme.border,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.presetText,
                    {
                      color: active
                        ? theme.onPrimary
                        : theme.heading,
                    },
                  ]}
                >
                  {grams} g
                </Text>
              </Pressable>
            );
          })}
        </View>

        {/* Portion validation message */}
        {!isValidPortion && (
          <Text
            accessibilityLiveRegion="polite"
            style={[
              styles.validationText,
              { color: theme.statusError },
            ]}
          >
            Enter a weight greater than 0 and no more
            than {MAX_PORTION_GRAMS} g.
          </Text>
        )}
      </View>

      {/* Nutritional calculation results */}
      {isValidPortion && (
        <>
          <View style={styles.summaryRow}>
            {/* Circular calorie indicator */}
            <View style={styles.ringWrap}>
              <Svg
                width={108}
                height={108}
                viewBox="0 0 108 108"
              >
                <Circle
                  cx="54"
                  cy="54"
                  r={radius}
                  fill="none"
                  stroke={theme.barTrack}
                  strokeWidth="10"
                />

                {progress > 0 && (
                  <Circle
                    cx="54"
                    cy="54"
                    r={radius}
                    fill="none"
                    stroke={
                      theme.isDark
                        ? theme.proteinBar
                        : theme.primary
                    }
                    strokeWidth="10"
                    strokeLinecap="round"
                    strokeDasharray={strokeDasharray}
                    transform="rotate(-90 54 54)"
                  />
                )}
              </Svg>

              <View style={styles.ringCenter}>
                <Text
                  numberOfLines={1}
                  adjustsFontSizeToFit
                  style={[
                    styles.kcalValue,
                    { color: theme.headingStrong },
                  ]}
                >
                  {kcal === null
                    ? 'N/A'
                    : `~${Math.round(kcal)}`}
                </Text>

                <Text
                  style={[
                    styles.kcalLabel,
                    { color: theme.textMuted },
                  ]}
                >
                  kcal
                </Text>
              </View>
            </View>

            {/* Macronutrient bars */}
            <View style={styles.barsCol}>
              <MacroBarRow
                label="PROTEIN"
                value={calculated?.protein_g}
                referenceValue={
                  nutrition.protein_g_per_100g
                }
                maxRef={MACRO_REFERENCE_MAX.protein}
                barColor={theme.proteinBar}
              />

              <MacroBarRow
                label="CARBOHYDRATES"
                value={calculated?.carbohydrates_g}
                referenceValue={
                  nutrition.carbohydrates_g_per_100g
                }
                maxRef={MACRO_REFERENCE_MAX.carbs}
                barColor={theme.carbsBar}
              />

              <MacroBarRow
                label="FAT"
                value={calculated?.fat_g}
                referenceValue={
                  nutrition.fat_g_per_100g
                }
                maxRef={MACRO_REFERENCE_MAX.fat}
                barColor={theme.fatBar}
              />

              <MacroBarRow
                label="FIBRE"
                value={calculated?.fibre_g}
                referenceValue={
                  nutrition.fibre_g_per_100g
                }
                maxRef={MACRO_REFERENCE_MAX.fibre}
                barColor={theme.fibreBar}
              />
            </View>
          </View>

          {/* Selected portion summary */}
          <Text
            style={[
              styles.portionSummary,
              { color: theme.textSecondary },
            ]}
          >
            Estimated nutrition for {portionGrams} g.
          </Text>

          <Text
            style={[
              styles.disclaimer,
              { color: theme.textMuted },
            ]}
          >
            Indicators represent reference nutrient
            density per 100 g, not daily intake targets.
          </Text>
        </>
      )}

      {/* Nutritional data source */}
      <View
        style={[
          styles.sourceBox,
          { borderTopColor: theme.border },
        ]}
      >
        <Text
          style={[
            styles.sourceText,
            { color: theme.textMuted },
          ]}
        >
          Source: {nutrition.data_source || 'Not specified'}
        </Text>

        {/* Clickable reference link */}
        {!isDemo && nutrition.source_url && (
          <Pressable
            accessibilityRole="link"
            accessibilityLabel="Open nutritional data reference"
            onPress={() =>
              openNutritionSource(nutrition.source_url)
            }
            hitSlop={8}
          >
            <Text
              style={[
                styles.sourceLink,
                { color: theme.accentText },
              ]}
            >
              View nutritional reference ↗
            </Text>
          </Pressable>
        )}

        {/* Nutrition disclaimer */}
        <Text
          style={[
            styles.disclaimer,
            { color: theme.textMuted },
          ]}
        >
          {isDemo
            ? 'Illustrative demo values, not verified nutrition data.'
            : 'Reference recipe estimates. Actual nutrition varies with ingredients, preparation and portion weight.'}
        </Text>
      </View>
    </View>
  );
}

// Component styles
const styles = StyleSheet.create({
  card: {
    borderRadius: RADII.xl,
    padding: 18,
    borderWidth: 1,
    shadowOffset: {
      width: 0,
      height: 6,
    },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 2,
  },

  // Header
  topHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 14,
    gap: 8,
  },

  eyebrow: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 1.1,
    flexShrink: 1,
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

  // Portion calculator
  portionSection: {
    gap: 10,
    marginBottom: 20,
  },

  portionLabel: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },

  portionInputWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    minHeight: 46,
  },

  portionInput: {
    flex: 1,
    fontFamily: FONT_SANS,
    fontSize: 16,
    fontWeight: '600',
    paddingVertical: 10,
  },

  portionUnit: {
    fontFamily: FONT_SANS,
    fontSize: 12,
  },

  presetsRow: {
    flexDirection: 'row',
    gap: 8,
  },

  presetButton: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 9,
    borderWidth: 1,
    borderRadius: RADII.pill,
  },

  presetText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '600',
  },

  validationText: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    lineHeight: 16,
  },

  // Nutritional summary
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
    width: 78,
  },

  kcalValue: {
    fontFamily: FONT_SERIF,
    fontSize: 22,
    fontWeight: '700',
    textAlign: 'center',
  },

  kcalLabel: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    marginTop: 1,
  },

  // Macronutrient bars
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
    flexWrap: 'wrap',
    gap: 4,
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

  // Portion summary
  portionSummary: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '600',
    marginTop: 14,
  },

  // Source attribution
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

  sourceLink: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '600',
    textDecorationLine: 'underline',
    marginTop: 8,
  },

  disclaimer: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    lineHeight: 16,
    marginTop: 8,
  },

  // Missing nutrition state
  unavailableTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 17,
    fontWeight: '700',
  },
});
