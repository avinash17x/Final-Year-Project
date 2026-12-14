import React, { useMemo, useState } from 'react';
import {
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { AlertCircle, ChevronRight, RefreshCw, Search } from 'lucide-react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AccountAvatar } from '../components/AccountAvatar';
import { BotanicalLoader } from '../components/BotanicalLoader';
import { ModeBadge } from '../components/BrandMark';
import { FoodIllustration } from '../components/FoodIllustration';
import { FadeView, MinimalPressable } from '../components/Motion';
import { FOOD_CATEGORIES } from '../data/foods';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';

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

  const [selectedCategory, setSelectedCategory] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');

  const filteredFoods = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return (foods || []).filter((item) => {
      const matchesCategory =
        selectedCategory === 'All' || item.category === selectedCategory;
      const matchesQuery =
        !q ||
        item.food_name.toLowerCase().includes(q) ||
        item.description?.toLowerCase().includes(q) ||
        item.model_label?.toLowerCase().includes(q);
      return matchesCategory && matchesQuery;
    });
  }, [foods, selectedCategory, searchQuery]);

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: theme.background }]}
      contentContainerStyle={[
        styles.content,
        { paddingTop: Math.max(insets.top, 16) + 8 },
      ]}
      showsVerticalScrollIndicator={false}
    >
      <FadeView triggerKey="foods">
        <View style={styles.header}>
          <View style={styles.headerTopRow}>
            <ModeBadge isDemo={isDemoMode} />
            <AccountAvatar
              user={currentUser}
              size={38}
              onPress={() => onNavigateTab?.('profile')}
            />
          </View>
          <Text style={[styles.title, { color: theme.heading }]}>
            Supported Foods
          </Text>
          <Text style={[styles.subtitle, { color: theme.textSecondary }]}>
            Active dishes covered by NutriGoa, with nutrition standardized per 100 grams.
          </Text>
        </View>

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
          <Search size={17} color={theme.textMuted} />
          <TextInput
            value={searchQuery}
            onChangeText={setSearchQuery}
            placeholder="Search dishes (e.g. Poha, Fish Curry)…"
            placeholderTextColor={theme.textMuted}
            style={[styles.searchInput, { color: theme.text }]}
            accessibilityLabel="Search supported foods"
          />
        </View>

        {/* Category Filter Chips */}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.categoriesRow}
        >
          {FOOD_CATEGORIES.map((category) => {
            const active = selectedCategory === category;
            return (
              <MinimalPressable
                key={category}
                onPress={() => setSelectedCategory(category)}
                style={[
                  styles.categoryPill,
                  {
                    backgroundColor: active
                      ? theme.primary
                      : theme.surfaceSecondary,
                    borderColor: active ? theme.primary : theme.border,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.categoryText,
                    { color: active ? theme.onPrimary : theme.heading },
                  ]}
                >
                  {category}
                </Text>
              </MinimalPressable>
            );
          })}
        </ScrollView>

        {/* Loading / Error / List */}
        {isLoading ? (
          <View style={styles.stateBox}>
            <BotanicalLoader size="sm" label="Loading supported foods…" />
          </View>
        ) : error ? (
          <View
            style={[
              styles.errorCard,
              {
                backgroundColor: theme.statusErrorSoft,
                borderColor: theme.statusError,
              },
            ]}
          >
            <AlertCircle size={18} color={theme.statusError} />
            <View style={styles.errorCol}>
              <Text style={[styles.errorText, { color: theme.text }]}>
                {error}
              </Text>
              <MinimalPressable
                onPress={onRefresh}
                style={[styles.retryBtn, { backgroundColor: theme.primary }]}
              >
                <RefreshCw size={14} color={theme.onPrimary} />
                <Text style={[styles.retryText, { color: theme.onPrimary }]}>
                  Retry
                </Text>
              </MinimalPressable>
            </View>
          </View>
        ) : filteredFoods.length === 0 ? (
          <View
            style={[
              styles.emptyCard,
              {
                backgroundColor: theme.surface,
                borderColor: theme.border,
              },
            ]}
          >
            <Text style={[styles.emptyTitle, { color: theme.headingStrong }]}>
              No matching dishes
            </Text>
            <Text style={[styles.emptySub, { color: theme.textSecondary }]}>
              Try clearing your search or switching back to the All category.
            </Text>
          </View>
        ) : (
          <View style={styles.list}>
            {filteredFoods.map((food) => (
              <MinimalPressable
                key={food.food_id}
                onPress={() => onSelectFood(food)}
                accessibilityLabel={`Open ${food.food_name} nutrition details`}
                style={[
                  styles.foodCard,
                  {
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                    shadowColor: theme.shadowColor,
                  },
                ]}
              >
                <FoodIllustration foodId={food.food_id} size={60} />

                <View style={styles.foodInfo}>
                  <View style={styles.foodTopLine}>
                    <Text
                      style={[styles.foodName, { color: theme.headingStrong }]}
                    >
                      {food.food_name}
                    </Text>
                    <View
                      style={[
                        styles.catBadge,
                        { backgroundColor: theme.surfaceSecondary },
                      ]}
                    >
                      <Text
                        style={[styles.catBadgeText, { color: theme.heading }]}
                      >
                        {food.category}
                      </Text>
                    </View>
                  </View>

                  <Text
                    style={[styles.foodDesc, { color: theme.textSecondary }]}
                    numberOfLines={2}
                  >
                    {food.description}
                  </Text>

                  <View style={styles.foodMetaRow}>
                    <Text
                      style={[styles.kcalChip, { color: theme.accentText }]}
                    >
                      {food.nutrition?.calories_kcal_per_100g != null
                        ? `${Math.round(food.nutrition.calories_kcal_per_100g)} kcal / 100 g`
                        : 'Nutrition lookup'}
                    </Text>
                    <Text style={[styles.idText, { color: theme.textMuted }]}>
                      {food.food_id}
                    </Text>
                  </View>
                </View>

                <ChevronRight size={18} color={theme.textMuted} />
              </MinimalPressable>
            ))}
          </View>
        )}
      </FadeView>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  content: {
    paddingHorizontal: 20,
    paddingBottom: 28,
  },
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
  stateBox: {
    paddingVertical: 36,
    alignItems: 'center',
    gap: 10,
  },
  stateText: {
    fontFamily: FONT_SANS,
    fontSize: 14,
  },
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
    gap: 10,
  },
  errorText: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    lineHeight: 19,
  },
  retryBtn: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: RADII.sm,
    gap: 6,
  },
  retryText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
  emptyCard: {
    padding: 24,
    borderRadius: RADII.lg,
    borderWidth: 1,
    alignItems: 'center',
    gap: 6,
  },
  emptyTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 17,
    fontWeight: '700',
  },
  emptySub: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    textAlign: 'center',
  },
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
    shadowOffset: { width: 0, height: 4 },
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
    gap: 8,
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
    marginTop: 2,
  },
  kcalChip: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '700',
  },
  idText: {
    fontFamily: FONT_SANS,
    fontSize: 11,
  },
});
