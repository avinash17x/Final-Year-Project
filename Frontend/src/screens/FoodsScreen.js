import { ScrollSurface, ScrollSection, ScrollInput } from '../components/ScrollSurface';

import React, {
  useEffect,
  useMemo,
  useState,
} from 'react';

import {
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import {
  AlertCircle,
  ChevronRight,
  RefreshCw,
  Search,
  X,
} from 'lucide-react-native';

import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AccountAvatar } from '../components/AccountAvatar';
import { BotanicalLoader } from '../components/BotanicalLoader';
import { ModeBadge } from '../components/BrandMark';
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

const ALL_CATEGORY = 'All';

function normalizeText(value) {
  return typeof value === 'string'
    ? value.trim().toLowerCase()
    : '';
}

function getFoodCategory(food) {
  return typeof food?.category === 'string' &&
    food.category.trim()
    ? food.category.trim()
    : 'Other';
}

function hasNutrition(food) {
  return (
    parseNutrient(
      food?.nutrition?.calories_kcal_per_100g
    ) !== null
  );
}

/**
 * Supported Foods catalogue.
 *
 * Features:
 * - Dynamic food categories
 * - Search and category filtering
 * - Nutrition availability statistics
 * - Reference calorie estimates
 * - Demo and live mode support
 * - Loading, error and empty states
 * - Light and dark theme support
 */
export function FoodsScreen({
  foods,
  isDemoMode,
  isLoading,
  error,
  currentUser,
  onNavigateTab,
  onRefresh,
  onSelectFood,
}) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();

  const [listTop,setListTop] = useState(null);
  const [selectedCategory, setSelectedCategory] =
    useState(ALL_CATEGORY);

  const [searchQuery, setSearchQuery] =
    useState('');

  // Only display active foods belonging to the
  // currently selected application mode.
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

      // Prevent illustrative records from being
      // displayed in live mode.
      if (!isDemoMode && food.isIllustrativeDemo) {
        return false;
      }

      return true;
    });
  }, [foods, isDemoMode]);

  // Generate categories dynamically from the
  // currently available food records.
  const categories = useMemo(() => {
    const uniqueCategories = new Set();

    activeFoods.forEach((food) => {
      const category = getFoodCategory(food);

      if (category !== ALL_CATEGORY) {
        uniqueCategories.add(category);
      }
    });

    return [
      ALL_CATEGORY,
      ...Array.from(uniqueCategories),
    ];
  }, [activeFoods]);

  // Ensure filtering remains valid if the
  // catalogue changes after an API refresh.
  const effectiveCategory = categories.includes(
    selectedCategory
  )
    ? selectedCategory
    : ALL_CATEGORY;

  useEffect(() => {
    if (
      !isLoading &&
      !error &&
      selectedCategory !== effectiveCategory
    ) {
      setSelectedCategory(effectiveCategory);
    }
  }, [
    selectedCategory,
    effectiveCategory,
    isLoading,
    error,
  ]);

  // Catalogue statistics
  const nutritionAvailableCount = useMemo(() => {
    return activeFoods.filter(hasNutrition).length;
  }, [activeFoods]);

  const totalFoods = activeFoods.length;

  // Apply search and category filters together.
  const filteredFoods = useMemo(() => {
    const query = normalizeText(searchQuery);

    const searchTerms = query
      ? query.split(/\s+/)
      : [];

    return activeFoods.filter((food) => {
      const category = getFoodCategory(food);

      const matchesCategory =
        effectiveCategory === ALL_CATEGORY ||
        category === effectiveCategory;

      const searchableText = [
        food.food_name,
        food.food_id,
        food.description,
        food.model_label,
        food.preparation_description,
        category,
      ]
        .map(normalizeText)
        .join(' ');

      const matchesQuery = searchTerms.every(
        (term) => searchableText.includes(term)
      );

      return matchesCategory && matchesQuery;
    });
  }, [
    activeFoods,
    effectiveCategory,
    searchQuery,
  ]);

  const hasFilters =
    searchQuery.trim().length > 0 ||
    effectiveCategory !== ALL_CATEGORY;

  const clearFilters = () => {
    setSearchQuery('');
    setSelectedCategory(ALL_CATEGORY);
  };

  return (
    <ScrollSurface keyboardAware automaticallyAdjustKeyboardInsets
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
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="none"
      showsVerticalScrollIndicator={false}
    >
      <FadeView triggerKey="foods">
        {/* Screen Header */}
        <ScrollSection hero style={styles.header}>
          <View style={styles.headerTopRow}>
            <ModeBadge isDemo={isDemoMode} />

            <AccountAvatar
              user={currentUser}
              size={38}
              onPress={() =>
                onNavigateTab?.('profile')
              }
            />
          </View>

          <Text
            style={[
              styles.title,
              { color: theme.heading },
            ]}
          >
            Supported Foods
          </Text>

          <Text
            style={[
              styles.subtitle,
              { color: theme.textSecondary },
            ]}
          >
            Explore everyday and Goan dishes with
            reference nutrition estimates per 100 grams.
          </Text>
        </ScrollSection>

        {/* Catalogue Statistics */}
        {!isLoading && !error && totalFoods > 0 && (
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

        {/* Search Input */}
        <View
          style={[
            styles.searchBox,
            {
              backgroundColor: theme.surface,
              borderColor: theme.border,
            },
          ]}
        >
          <Search
            size={17}
            color={theme.textMuted}
          />

          <ScrollInput
            value={searchQuery}
            onChangeText={setSearchQuery}
            placeholder="Search dishes..."
            placeholderTextColor={theme.textMuted}
            autoCorrect={false}
            autoCapitalize="none"
            returnKeyType="search"
            accessibilityLabel="Search supported foods"
            style={[
              styles.searchInput,
              { color: theme.text },
            ]}
          />

          {searchQuery.length > 0 && (
            <MinimalPressable
              onPress={() => setSearchQuery('')}
              accessibilityLabel="Clear search"
              hitSlop={8}
              style={styles.clearSearchButton}
            >
              <X
                size={17}
                color={theme.textMuted}
              />
            </MinimalPressable>
          )}
        </View>

        {/* Dynamic Category Filter Chips */}
        {!isLoading &&
          !error &&
          categories.length > 1 && (
            <ScrollView
              horizontal
              keyboardShouldPersistTaps="handled"
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={
                styles.categoriesRow
              }
            >
              {categories.map((category) => {
                const active =
                  effectiveCategory === category;

                return (
                  <MinimalPressable
                    key={category}
                    onPress={() =>
                      setSelectedCategory(category)
                    }
                    accessibilityRole="button"
                    accessibilityLabel={
                      `Filter by ${category}`
                    }
                    accessibilityState={{
                      selected: active,
                    }}
                    style={[
                      styles.categoryPill,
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
                        styles.categoryText,
                        {
                          color: active
                            ? theme.onPrimary
                            : theme.heading,
                        },
                      ]}
                    >
                      {category}
                    </Text>
                  </MinimalPressable>
                );
              })}
            </ScrollView>
          )}

        {/* Loading State */}
        {isLoading ? (
          <View style={styles.stateBox}>
            <BotanicalLoader
              size="sm"
              label="Loading supported foods…"
            />
          </View>
        ) : error ? (
          /* Error State */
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
              size={18}
              color={theme.statusError}
            />

            <View style={styles.errorCol}>
              <Text
                style={[
                  styles.errorTitle,
                  { color: theme.headingStrong },
                ]}
              >
                Catalogue unavailable
              </Text>

              <Text
                style={[
                  styles.errorText,
                  { color: theme.text },
                ]}
              >
                {typeof error === 'string'
                  ? error
                  : 'Unable to load supported foods.'}
              </Text>

              {!isDemoMode && (
                <Text
                  style={[
                    styles.errorHint,
                    { color: theme.textSecondary },
                  ]}
                >
                  Check your backend connection and
                  try again. Demo records are not
                  substituted in live mode.
                </Text>
              )}

              <MinimalPressable
                onPress={onRefresh}
                accessibilityLabel="Retry loading catalogue"
                style={[
                  styles.retryBtn,
                  { backgroundColor: theme.primary },
                ]}
              >
                <RefreshCw
                  size={14}
                  color={theme.onPrimary}
                />

                <Text
                  style={[
                    styles.retryText,
                    { color: theme.onPrimary },
                  ]}
                >
                  Retry
                </Text>
              </MinimalPressable>
            </View>
          </View>
        ) : totalFoods === 0 ? (
          /* Empty Catalogue State */
          <View
            style={[
              styles.emptyCard,
              {
                backgroundColor: theme.surface,
                borderColor: theme.border,
              },
            ]}
          >
            <AlertCircle
              size={28}
              color={theme.textMuted}
            />

            <Text
              style={[
                styles.emptyTitle,
                { color: theme.headingStrong },
              ]}
            >
              No supported foods available
            </Text>

            <Text
              style={[
                styles.emptySub,
                { color: theme.textSecondary },
              ]}
            >
              The catalogue currently contains no
              available dishes. Try refreshing it.
            </Text>

            <MinimalPressable
              onPress={onRefresh}
              accessibilityLabel="Refresh catalogue"
              style={[
                styles.emptyAction,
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
                  styles.emptyActionText,
                  { color: theme.heading },
                ]}
              >
                Refresh catalogue
              </Text>
            </MinimalPressable>
          </View>
        ) : (
          <>
            {/* Search Results Summary */}
            <ScrollSection style={styles.resultsHeader}>
              <Text
                style={[
                  styles.resultsText,
                  { color: theme.textSecondary },
                ]}
              >
                {filteredFoods.length} of {totalFoods}{' '}
                dishes
              </Text>

              {hasFilters && (
                <MinimalPressable
                  onPress={clearFilters}
                  accessibilityLabel="Clear all filters"
                  hitSlop={8}
                >
                  <Text
                    style={[
                      styles.clearFiltersText,
                      { color: theme.accentText },
                    ]}
                  >
                    Clear filters
                  </Text>
                </MinimalPressable>
              )}
            </ScrollSection>

            {filteredFoods.length === 0 ? (
              /* No Matching Search Results */
              <View
                style={[
                  styles.emptyCard,
                  {
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              >
                <Search
                  size={28}
                  color={theme.textMuted}
                />

                <Text
                  style={[
                    styles.emptyTitle,
                    { color: theme.headingStrong },
                  ]}
                >
                  No matching dishes
                </Text>

                <Text
                  style={[
                    styles.emptySub,
                    { color: theme.textSecondary },
                  ]}
                >
                  Try another search term or select
                  a different food category.
                </Text>

                <MinimalPressable
                  onPress={clearFilters}
                  accessibilityLabel="Reset search and category"
                  style={[
                    styles.emptyAction,
                    {
                      backgroundColor:
                        theme.surfaceSecondary,
                      borderColor: theme.borderStrong,
                    },
                  ]}
                >
                  <Text
                    style={[
                      styles.emptyActionText,
                      { color: theme.heading },
                    ]}
                  >
                    Clear filters
                  </Text>
                </MinimalPressable>
              </View>
            ) : (
              /* Supported Food Cards */
              <View style={styles.list} onLayout={e=>setListTop(e.nativeEvent.layout.y)}>
                {filteredFoods.map((food) => {
                  const nutritionAvailable =
                    hasNutrition(food);

                  return (
                    <ScrollSection key={food.food_id} origin={listTop}>
                    <MinimalPressable

                      onPress={() =>
                        onSelectFood?.(food)
                      }
                      accessibilityLabel={
                        `Open ${food.food_name} nutrition details`
                      }
                      style={[
                        styles.foodCard,
                        {
                          backgroundColor:
                            theme.surface,
                          borderColor: theme.border,
                          shadowColor:
                            theme.shadowColor,
                        },
                      ]}
                    >
                      <FoodIllustration
                        foodId={food.food_id}
                        size={60}
                      />

                      <View style={styles.foodInfo}>
                        {/* Food Name and Category */}
                        <View
                          style={styles.foodTopLine}
                        >
                          <Text
                            style={[
                              styles.foodName,
                              {
                                color:
                                  theme.headingStrong,
                              },
                            ]}
                          >
                            {food.food_name}
                          </Text>

                          <View
                            style={[
                              styles.catBadge,
                              {
                                backgroundColor:
                                  theme.surfaceSecondary,
                              },
                            ]}
                          >
                            <Text
                              style={[
                                styles.catBadgeText,
                                { color: theme.heading },
                              ]}
                            >
                              {getFoodCategory(food)}
                            </Text>
                          </View>
                        </View>

                        {/* Food Description */}
                        {food.description ? (
                          <Text
                            numberOfLines={2}
                            style={[
                              styles.foodDesc,
                              {
                                color:
                                  theme.textSecondary,
                              },
                            ]}
                          >
                            {food.description}
                          </Text>
                        ) : null}

                        {/* Nutrition and Food ID */}
                        <View
                          style={styles.foodMetaRow}
                        >
                          <Text
                            style={[
                              styles.kcalChip,
                              {
                                color:
                                  nutritionAvailable
                                    ? theme.accentText
                                    : theme.textSecondary,
                              },
                            ]}
                          >
                            {formatCaloriesPer100g(
                              food.nutrition
                            )}
                          </Text>

                          <Text
                            style={[
                              styles.idText,
                              {
                                color: theme.textMuted,
                              },
                            ]}
                          >
                            {food.food_id}
                          </Text>
                        </View>
                      </View>

                      <ChevronRight
                        size={18}
                        color={theme.textMuted}
                      />
                    </MinimalPressable>
                    </ScrollSection>
                  );
                })}
              </View>
            )}

            {/* Nutrition Information Note */}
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
                  : 'Nutrition values are reference recipe estimates per 100 g. Actual values vary with ingredients and preparation.'}
              </Text>
            </ScrollSection>
          </>
        )}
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

  // Screen Header
  header: {
    gap: 8,
    marginBottom: 16,
  },

  headerTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },

  title: {
    fontFamily: FONT_SERIF,
    fontSize: 27,
    fontWeight: '700',
    marginTop: 2,
  },

  subtitle: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    lineHeight: 20,
  },

  // Catalogue Statistics
  statsCard: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: RADII.lg,
    borderWidth: 1,
    paddingVertical: 14,
    paddingHorizontal: 12,
    marginBottom: 16,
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

  // Search Input
  searchBox: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: RADII.md,
    borderWidth: 1,
    paddingHorizontal: 13,
    height: 46,
    gap: 9,
    marginBottom: 12,
  },

  searchInput: {
    flex: 1,
    fontFamily: FONT_SANS,
    fontSize: 14,
  },

  clearSearchButton: {
    alignItems: 'center',
    justifyContent: 'center',
    padding: 4,
  },

  // Category Filters
  categoriesRow: {
    gap: 8,
    paddingBottom: 14,
  },

  categoryPill: {
    paddingHorizontal: 15,
    paddingVertical: 8,
    borderRadius: RADII.pill,
    borderWidth: 1,
  },

  categoryText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },

  // Search Results Header
  resultsHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 12,
    gap: 8,
  },

  resultsText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '600',
  },

  clearFiltersText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '700',
  },

  // Loading State
  stateBox: {
    paddingVertical: 36,
    alignItems: 'center',
    gap: 10,
  },

  // Error State
  errorCard: {
    flexDirection: 'row',
    padding: 14,
    borderRadius: RADII.lg,
    borderWidth: 1,
    gap: 10,
    alignItems: 'flex-start',
  },

  errorCol: {
    flex: 1,
    gap: 8,
  },

  errorTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 16,
    fontWeight: '700',
  },

  errorText: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    lineHeight: 19,
  },

  errorHint: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
  },

  retryBtn: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 14,
    paddingVertical: 9,
    borderRadius: RADII.sm,
    gap: 6,
    marginTop: 4,
  },

  retryText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },

  // Empty State
  emptyCard: {
    padding: 24,
    borderRadius: RADII.lg,
    borderWidth: 1,
    alignItems: 'center',
    gap: 10,
  },

  emptyTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 17,
    fontWeight: '700',
    textAlign: 'center',
  },

  emptySub: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 19,
    textAlign: 'center',
  },

  emptyAction: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: RADII.md,
    borderWidth: 1,
    marginTop: 4,
    gap: 7,
  },

  emptyActionText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '700',
  },

  // Food Catalogue
  list: {
    gap: 12,
  },

  foodCard: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 14,
    borderRadius: RADII.lg,
    borderWidth: 1,
    gap: 12,
    shadowOffset: {
      width: 0,
      height: 4,
    },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 1,
  },

  foodInfo: {
    flex: 1,
    gap: 5,
  },

  foodTopLine: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    gap: 6,
  },

  foodName: {
    fontFamily: FONT_SERIF,
    fontSize: 17,
    fontWeight: '700',
    flexShrink: 1,
  },

  catBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: RADII.pill,
  },

  catBadgeText: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    fontWeight: '700',
  },

  foodDesc: {
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    lineHeight: 17,
  },

  foodMetaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    marginTop: 2,
    gap: 4,
  },

  kcalChip: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '700',
    flexShrink: 1,
  },

  idText: {
    fontFamily: FONT_SANS,
    fontSize: 11,
  },

  // Nutrition Disclaimer
  noteBox: {
    borderRadius: RADII.md,
    padding: 12,
    borderWidth: 1,
    marginTop: 18,
  },

  noteText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
    textAlign: 'center',
  },
});
