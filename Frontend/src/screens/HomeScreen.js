import Svg, {
  Defs,
  LinearGradient,
  Stop,
  Rect,
  Ellipse,
} from 'react-native-svg';
import { ScrollSurface, ScrollSection } from '../components/ScrollSurface';

import React, { useMemo } from 'react';

import {
  StyleSheet,
  Text,
  View,
} from 'react-native';

import {
  AlertCircle,
  ArrowRight,
  Camera,
  Moon,
  RefreshCw,
  Sun,
  UtensilsCrossed,
} from 'lucide-react-native';

import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AccountAvatar } from '../components/AccountAvatar';
import { BotanicalLoader } from '../components/BotanicalLoader';
import { BrandHeader, ModeBadge } from '../components/BrandMark';
import { FoodIllustration } from '../components/FoodIllustration';

import {
  FadeView,
  MinimalPressable,
} from '../components/Motion';

import { useTheme } from '../theme/ThemeContext';

import {
  FONT_SANS,
  FONT_SERIF,
  RADII,
} from '../theme/typography';

import {
  formatCaloriesPer100g,
  parseNutrient,
} from '../utils/nutrition';

const FEATURED_FOOD_LIMIT = 4;

/**
 * NutriGoa Home Screen
 *
 * Features:
 * - Personalized user greeting
 * - Authentication navigation
 * - Light and dark theme support
 * - Dynamic catalogue statistics
 * - Food recognition navigation
 * - Featured food previews
 * - Catalogue loading and error handling
 * - Demo and live mode separation
 */
export function HomeScreen({
  foods,
  isDemoMode,
  isLoading = false,
  error = null,
  currentUser,
  onOpenAuth,
  onNavigateTab,
  onSelectFood,
  onRefresh,
}) {
  const { theme, toggleTheme } = useTheme();
  const insets = useSafeAreaInsets();

  // Personalized greeting
  const firstName =
    currentUser?.full_name?.trim().split(/\s+/)[0] ||
    null;

  // Validate catalogue records and prevent
  // illustrative demo data from appearing in live mode.
  const activeFoods = useMemo(() => {
    if (!Array.isArray(foods)) {
      return [];
    }

    return foods.filter((food) => {
      if (
        !food ||
        !food.food_id ||
        typeof food.food_name !== 'string' ||
        !food.food_name.trim() ||
        food.is_active === false
      ) {
        return false;
      }

      if (!isDemoMode && food.isIllustrativeDemo) {
        return false;
      }

      return true;
    });
  }, [foods, isDemoMode]);

  // Dynamic catalogue statistics
  const totalFoods = activeFoods.length;

  const nutritionAvailableCount = useMemo(() => {
    return activeFoods.filter((food) => {
      return (
        parseNutrient(
          food.nutrition?.calories_kcal_per_100g
        ) !== null
      );
    }).length;
  }, [activeFoods]);

  const catalogueReady = !isLoading && !error;

  // Featured dishes are derived from the catalogue.
  const featuredFoods = useMemo(() => {
    if (!catalogueReady) {
      return [];
    }

    return activeFoods.slice(
      0,
      FEATURED_FOOD_LIMIT
    );
  }, [activeFoods, catalogueReady]);

  // Dynamic catalogue status label
  const catalogueLabel = isLoading
    ? 'LOADING CATALOGUE'
    : error
      ? 'CATALOGUE UNAVAILABLE'
      : `${totalFoods} SUPPORTED ${
          totalFoods === 1 ? 'DISH' : 'DISHES'
        }`;

  // Generate a short catalogue preview description.
  const catalogueDescription = useMemo(() => {
    if (isLoading) {
      return 'Loading the food catalogue…';
    }

    if (error) {
      return 'Open the catalogue to retry loading dishes.';
    }

    if (activeFoods.length === 0) {
      return 'No supported dishes are currently available.';
    }

    const names = activeFoods
      .slice(0, 4)
      .map((food) => food.food_name);

    return (
      names.join(', ') +
      (activeFoods.length > 4 ? ' & more' : '')
    );
  }, [activeFoods, isLoading, error]);

  // Retry through the parent catalogue handler.
  // Until App.js passes onRefresh, open Foods instead.
  const handleRefresh = () => {
    if (typeof onRefresh === 'function') {
      onRefresh();
    } else {
      onNavigateTab?.('foods');
    }
  };

  return (
    <ScrollSurface
      style={[
        styles.container,
        { backgroundColor: theme.background },
      ]}
      contentContainerStyle={[
        styles.content,
        {
          paddingTop:
            Math.max(insets.top, 16) + 8,
        },
      ]}
      showsVerticalScrollIndicator={false}
    >
      <FadeView triggerKey="home">
        {/* Brand Header */}
        <BrandHeader
          rightSlot={
            <View style={styles.headerActions}>
              <AccountAvatar
                user={currentUser}
                size={42}
                showSignInPill
                onPress={() =>
                  currentUser
                    ? onNavigateTab?.('profile')
                    : onOpenAuth?.('signin')
                }
              />

              {/* Theme Switcher */}
              <MinimalPressable
                onPress={toggleTheme}
                accessibilityLabel={
                  `Switch to ${
                    theme.isDark ? 'light' : 'dark'
                  } theme`
                }
                style={[
                  styles.themeButton,
                  {
                    backgroundColor:
                      theme.surfaceSecondary,
                    borderColor: theme.border,
                  },
                ]}
              >
                {theme.isDark ? (
                  <Sun
                    size={18}
                    color={theme.isDark ? theme.softSage : theme.heading}
                  />
                ) : (
                  <Moon
                    size={18}
                    color={theme.heading}
                  />
                )}
              </MinimalPressable>
            </View>
          }
        />

        {/* Personalized Greeting */}
        <ScrollSection hero style={styles.greetingBlock}>
          <ModeBadge isDemo={isDemoMode} />

          <Text
            style={[
              styles.heroTitle,
              { color: theme.heading },
            ]}
          >
            {firstName
              ? `Welcome, ${firstName}`
              : 'Know what’s on your plate'}
          </Text>

          <Text
            style={[
              styles.heroSubtitle,
              { color: theme.textSecondary },
            ]}
          >
            Identify everyday and Goan dishes from a
            photo and explore reference nutrition
            estimates for your selected portion.
          </Text>
        </ScrollSection>

        {/* Primary Scan Hero Card */}
        <ScrollSection hero
          style={[
            styles.heroCard,
            {
              backgroundColor: theme.heroStart,
              borderColor: theme.heroEdge,

              shadowColor: theme.shadowColor,
            },
          ]}
        >
          <View
            pointerEvents="none"
            accessible={false}
            style={[
              StyleSheet.absoluteFillObject,
              {
                borderRadius: RADII.xl - 1,
                overflow: 'hidden',
              },
            ]}
          >
            <Svg
              width="100%"
              height="100%"
              viewBox="0 0 360 280"
              preserveAspectRatio="none"
            >
              <Defs>
                <LinearGradient
                  id="meal"
                  x1="0%"
                  y1="0%"
                  x2="100%"
                  y2="60%"
                >
                  <Stop
                    offset="0%"
                    stopColor={theme.heroStart}
                  />
                  <Stop
                    offset="100%"
                    stopColor={theme.heroEnd}
                  />
                </LinearGradient>
              </Defs>

              <Rect
                width="360"
                height="280"
                fill="url(#meal)"
              />

              {Array.from({ length: 12 }, (_, i) => (
                <Ellipse
                  key={i}
                  cx={374}
                  cy={-50}
                  rx={68 + i * 19}
                  ry={63 + i * 18}
                  fill="none"
                  stroke={
                    theme.isDark
                      ? '#B9F1D3'
                      : '#297650'
                  }
                  strokeOpacity={0.19 - i * 0.015}
                  strokeWidth={0.9}
                />
              ))}
            </Svg>
          </View>

          <View style={styles.heroCardTop}>
            {/* Dynamic Supported Dish Count */}
            <View
              style={[
                styles.dishPill,
                {
                  backgroundColor:
                    theme.chip,
                },
              ]}
            >
              <View style={[styles.dishDot, { backgroundColor: theme.accent }]} />

              <Text style={[styles.dishPillText, { color: theme.heroText }]}>
                {catalogueLabel}
              </Text>
            </View>

            <FoodIllustration
              foodId="FOOD007"
              size={62}
            />
          </View>

          <Text style={[styles.heroCardTitle, { color: theme.heroText }]}>
            Analyze a meal photo
          </Text>

          <Text style={[styles.heroCardBody, { color: theme.heroBody }]}>
            Use your camera or photo library to identify
            supported dishes and estimate calories,
            protein, carbohydrates, fat and fibre for
            your portion.
          </Text>

          <MinimalPressable
            onPress={() =>
              onNavigateTab?.('scan')
            }
            accessibilityLabel="Scan a dish"
            style={[
              styles.scanCta,
              {
                backgroundColor: theme.scanButton,
              },
            ]}
          >
            <Camera
              size={18}
              color={theme.scanLabel}
              strokeWidth={2.2}
            />

            <Text style={[styles.scanCtaText, { color: theme.scanLabel }]}>
              Scan a Dish
            </Text>

            <ArrowRight
              size={16}
              color={theme.scanLabel}
              strokeWidth={2.2}
            />
          </MinimalPressable>
        </ScrollSection>

        {/* Dynamic Catalogue Statistics */}
        {catalogueReady && totalFoods > 0 && (
          <ScrollSection
            style={[
              styles.statsCard,
              {
                backgroundColor: theme.surface,
                borderColor: theme.border,
              },
            ]}
          >
            <View style={styles.statItem}>
              <Text
                style={[
                  styles.statValue,
                  { color: theme.headingStrong },
                ]}
              >
                {totalFoods}
              </Text>

              <Text
                style={[
                  styles.statLabel,
                  { color: theme.textSecondary },
                ]}
              >
                Supported dishes
              </Text>
            </View>

            <View
              style={[
                styles.statDivider,
                { backgroundColor: theme.border },
              ]}
            />

            <View style={styles.statItem}>
              <Text
                style={[
                  styles.statValue,
                  { color: theme.headingStrong },
                ]}
              >
                {nutritionAvailableCount}/{totalFoods}
              </Text>

              <Text
                style={[
                  styles.statLabel,
                  { color: theme.textSecondary },
                ]}
              >
                {isDemoMode
                  ? 'Demo nutrition'
                  : 'Nutrition available'}
              </Text>
            </View>
          </ScrollSection>
        )}

        {/* Browse Supported Foods */}
        <MinimalPressable
          onPress={() =>
            onNavigateTab?.('foods')
          }
          accessibilityLabel="Browse supported food catalogue"
          style={[
            styles.secondaryBanner,
            {
              backgroundColor:
                theme.surfaceSecondary,
              borderColor: theme.border,
            },
          ]}
        >
          <View
            style={[
              styles.secondaryIconWrap,
              {
                backgroundColor: theme.isDark ? theme.surfaceMuted : theme.surface,
              },
            ]}
          >
            <UtensilsCrossed
              size={18}
              color={theme.isDark ? theme.softSage : theme.heading}
            />
          </View>

          <View style={styles.secondaryTextCol}>
            <Text
              style={[
                styles.secondaryTitle,
                { color: theme.headingStrong },
              ]}
            >
              Explore supported foods
            </Text>

            <Text
              style={[
                styles.secondarySub,
                { color: theme.textSecondary },
              ]}
              numberOfLines={2}
            >
              {catalogueDescription}
            </Text>
          </View>

          <ArrowRight
            size={18}
            color={theme.isDark ? theme.softSage : theme.heading}
          />
        </MinimalPressable>

        {/* Featured Foods Section Header */}
        <ScrollSection style={styles.sectionHeader}>
          <View style={styles.sectionTextCol}>
            <Text
              style={[
                styles.sectionTitle,
                { color: theme.heading },
              ]}
            >
              Featured dishes
            </Text>

            <Text
              style={[
                styles.sectionSub,
                { color: theme.textSecondary },
              ]}
            >
              {isDemoMode
                ? 'Illustrative values per 100 g'
                : 'Reference estimates per 100 g'}
            </Text>
          </View>

          <MinimalPressable
            onPress={() =>
              onNavigateTab?.('foods')
            }
            accessibilityLabel="See all supported foods"
            hitSlop={8}
          >
            <Text
              style={[
                styles.seeAll,
                { color: theme.accentText },
              ]}
            >
              See all →
            </Text>
          </MinimalPressable>
        </ScrollSection>

        {/* Catalogue Loading State */}
        {isLoading ? (
          <View
            style={[
              styles.stateCard,
              {
                backgroundColor: theme.surface,
                borderColor: theme.border,
              },
            ]}
          >
            <BotanicalLoader
              size="sm"
              label="Loading featured dishes…"
            />
          </View>
        ) : error ? (
          /* Catalogue Error State */
          <View
            style={[
              styles.errorCard,
              {
                backgroundColor:
                  theme.statusErrorSoft,
                borderColor: theme.statusError,
              },
            ]}
          >
            <AlertCircle
              size={20}
              color={theme.statusError}
            />

            <View style={styles.errorContent}>
              <Text
                style={[
                  styles.stateTitle,
                  { color: theme.headingStrong },
                ]}
              >
                Catalogue unavailable
              </Text>

              <Text
                style={[
                  styles.stateDescription,
                  { color: theme.textSecondary },
                ]}
              >
                {typeof error === 'string'
                  ? error
                  : 'Unable to load supported dishes.'}
              </Text>

              {!isDemoMode && (
                <Text
                  style={[
                    styles.stateDescription,
                    { color: theme.textSecondary },
                  ]}
                >
                  Demo records are not substituted
                  in live mode.
                </Text>
              )}

              <MinimalPressable
                onPress={handleRefresh}
                accessibilityLabel="Retry loading food catalogue"
                style={[
                  styles.retryButton,
                  {
                    backgroundColor: theme.primary,
                  },
                ]}
              >
                <RefreshCw
                  size={15}
                  color={theme.onPrimary}
                />

                <Text
                  style={[
                    styles.retryButtonText,
                    { color: theme.onPrimary },
                  ]}
                >
                  Retry
                </Text>
              </MinimalPressable>
            </View>
          </View>
        ) : featuredFoods.length === 0 ? (
          /* Empty Catalogue State */
          <View
            style={[
              styles.stateCard,
              {
                backgroundColor: theme.surface,
                borderColor: theme.border,
              },
            ]}
          >
            <UtensilsCrossed
              size={28}
              color={theme.textMuted}
            />

            <Text
              style={[
                styles.stateTitle,
                { color: theme.headingStrong },
              ]}
            >
              No dishes available
            </Text>

            <Text
              style={[
                styles.stateDescription,
                styles.centerText,
                { color: theme.textSecondary },
              ]}
            >
              No supported food records are currently
              available. Try refreshing the catalogue.
            </Text>

            <MinimalPressable
              onPress={handleRefresh}
              accessibilityLabel="Refresh food catalogue"
              style={[
                styles.refreshButton,
                {
                  backgroundColor:
                    theme.surfaceSecondary,
                  borderColor: theme.borderStrong,
                },
              ]}
            >
              <RefreshCw
                size={14}
                color={theme.heading}
              />

              <Text
                style={[
                  styles.refreshButtonText,
                  { color: theme.heading },
                ]}
              >
                Refresh catalogue
              </Text>
            </MinimalPressable>
          </View>
        ) : (
          /* Featured Food Grid */
          <ScrollSection style={styles.grid}>
            {featuredFoods.map((food) => {
              const nutritionAvailable =
                parseNutrient(
                  food.nutrition
                    ?.calories_kcal_per_100g
                ) !== null;

              return (
                <MinimalPressable
                  key={food.food_id}
                  onPress={() =>
                    onSelectFood?.(food)
                  }
                  accessibilityLabel={
                    `View details for ${food.food_name}`
                  }
                  style={[
                    styles.foodTile,
                    {
                      backgroundColor: theme.surface,
                      borderColor: theme.border,
                      shadowColor: theme.shadowColor,
                    },
                  ]}
                >
                  <View style={styles.tileTopRow}>
                    <FoodIllustration
                      foodId={food.food_id}
                      size={52}
                    />

                    <View
                      style={[
                        styles.catChip,
                        {
                          backgroundColor:
                            theme.surfaceSecondary,
                        },
                      ]}
                    >
                      <Text
                        numberOfLines={1}
                        style={[
                          styles.catChipText,
                          { color: theme.heading },
                        ]}
                      >
                        {food.category?.trim() ||
                          'Other'}
                      </Text>
                    </View>
                  </View>

                  <Text
                    numberOfLines={2}
                    style={[
                      styles.tileTitle,
                      { color: theme.headingStrong },
                    ]}
                  >
                    {food.food_name}
                  </Text>

                  <Text
                    style={[
                      styles.tileMeta,
                      {
                        color: nutritionAvailable
                          ? theme.accentText
                          : theme.textSecondary,
                      },
                    ]}
                  >
                    {formatCaloriesPer100g(
                      food.nutrition
                    )}
                  </Text>
                </MinimalPressable>
              );
            })}
          </ScrollSection>
        )}

        {/* Nutrition Disclaimer */}
        <ScrollSection
          style={[
            styles.noteBox,
            {
              backgroundColor: theme.surfaceMuted,
              borderColor: theme.border,
            },
          ]}
        >
          <Text
            style={[
              styles.noteText,
              { color: theme.textSecondary },
            ]}
          >
            {isDemoMode
              ? 'Demo nutrition values are illustrative and are not verified nutritional information.'
              : 'Nutrition values are reference recipe estimates. Actual nutrition varies with ingredients, preparation and portion weight.'}
          </Text>

          <Text
            style={[
              styles.noteText,
              { color: theme.textSecondary },
            ]}
          >
            NutriGoa is not a medical or dietary
            advice tool.
          </Text>
        </ScrollSection>
      </FadeView>
    </ScrollSurface>
  );
}

// Component Styles
const styles = StyleSheet.create({
  container: {
    flex: 1,
  },

  content: {
    paddingHorizontal: 20,
    paddingBottom: 28,
  },

  // Header
  headerActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },

  themeButton: {
    width: 42,
    height: 42,
    borderRadius: RADII.pill,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },

  // Personalized Greeting
  greetingBlock: {
    gap: 8,
    marginBottom: 18,
  },

  heroTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 28,
    fontWeight: '700',
    lineHeight: 34,
    marginTop: 4,
  },

  heroSubtitle: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    lineHeight: 20,
  },

  // Primary Scan Hero Card
  heroCard: {
    borderRadius: RADII.xl,
    padding: 20,
    borderWidth: 1,
    marginBottom: 14,
    shadowOffset: {
      width: 0,
      height: 8,
    },
    shadowOpacity: 0.05,
    shadowRadius: 14,
    elevation: 3,
  },

  heroCardTop: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    marginBottom: 8,
    gap: 8,
  },

  dishPill: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.pill,
    flexShrink: 1,
    gap: 6,
  },

  dishDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },

  dishPillText: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.8,
    flexShrink: 1,
  },

  heroCardTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 22,
    fontWeight: '700',
    marginBottom: 6,
  },

  heroCardBody: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    lineHeight: 19,
    marginBottom: 16,
  },

  scanCta: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 14,
    paddingHorizontal: 18,
    borderRadius: RADII.md,
    gap: 8,
  },

  scanCtaText: {
    fontFamily: FONT_SANS,
    fontSize: 15,
    fontWeight: '700',
  },

  // Catalogue Statistics
  statsCard: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 14,
    paddingHorizontal: 12,
    borderRadius: RADII.lg,
    borderWidth: 1,
    marginBottom: 14,
  },

  statItem: {
    flex: 1,
    alignItems: 'center',
    gap: 4,
  },

  statValue: {
    fontFamily: FONT_SERIF,
    fontSize: 23,
    fontWeight: '700',
  },

  statLabel: {
    fontFamily: FONT_SANS,
    fontSize: 11.5,
    fontWeight: '500',
    textAlign: 'center',
  },

  statDivider: {
    width: 1,
    height: 36,
    marginHorizontal: 8,
  },

  // Browse Foods Banner
  secondaryBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 14,
    borderRadius: RADII.lg,
    borderWidth: 1,
    gap: 12,
    marginBottom: 22,
  },

  secondaryIconWrap: {
    width: 40,
    height: 40,
    borderRadius: RADII.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },

  secondaryTextCol: {
    flex: 1,
  },

  secondaryTitle: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '700',
  },

  secondarySub: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
    marginTop: 2,
  },

  // Featured Foods Header
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    marginBottom: 12,
    gap: 8,
  },

  sectionTextCol: {
    flex: 1,
  },

  sectionTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 20,
    fontWeight: '700',
  },

  sectionSub: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    marginTop: 2,
  },

  seeAll: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },

  // Loading and Empty States
  stateCard: {
    padding: 24,
    borderRadius: RADII.lg,
    borderWidth: 1,
    alignItems: 'center',
    gap: 10,
    marginBottom: 18,
  },

  stateTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 17,
    fontWeight: '700',
  },

  stateDescription: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 19,
  },

  centerText: {
    textAlign: 'center',
  },

  // Error State
  errorCard: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    padding: 16,
    borderRadius: RADII.lg,
    borderWidth: 1,
    gap: 10,
    marginBottom: 18,
  },

  errorContent: {
    flex: 1,
    gap: 8,
  },

  retryButton: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    paddingHorizontal: 15,
    paddingVertical: 10,
    borderRadius: RADII.md,
    gap: 7,
    marginTop: 4,
  },

  retryButtonText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },

  refreshButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 15,
    paddingVertical: 10,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 7,
    marginTop: 4,
  },

  refreshButtonText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '700',
  },

  // Featured Food Grid
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    rowGap: 12,
    marginBottom: 18,
  },

  foodTile: {
    width: '48%',
    borderRadius: RADII.lg,
    padding: 14,
    borderWidth: 1,
    shadowOffset: {
      width: 0,
      height: 4,
    },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 1,
  },

  tileTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    marginBottom: 10,
    gap: 4,
  },

  catChip: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: RADII.pill,
    flexShrink: 1,
  },

  catChipText: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    fontWeight: '700',
  },

  tileTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 16,
    fontWeight: '700',
    marginBottom: 4,
  },

  tileMeta: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
    fontWeight: '600',
  },

  // Nutrition Disclaimer
  noteBox: {
    borderRadius: RADII.md,
    padding: 12,
    borderWidth: 1,
    gap: 8,
  },

  noteText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
    textAlign: 'center',
  },
});
