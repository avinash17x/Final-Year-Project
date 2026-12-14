import React from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import {
  ArrowRight,
  Camera,
  Moon,
  Sun,
  UtensilsCrossed,
} from 'lucide-react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AccountAvatar } from '../components/AccountAvatar';
import { BrandHeader, ModeBadge } from '../components/BrandMark';
import { FoodIllustration } from '../components/FoodIllustration';
import { FadeView, MinimalPressable } from '../components/Motion';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';

export function HomeScreen({
  foods,
  isDemoMode,
  currentUser,
  onOpenAuth,
  onNavigateTab,
  onSelectFood,
}) {
  const { theme, toggleTheme } = useTheme();
  const insets = useSafeAreaInsets();
  const featuredFoods = (foods || []).slice(0, 4);
  const firstName = currentUser?.full_name?.trim().split(/\s+/)[0] || null;

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: theme.background }]}
      contentContainerStyle={[
        styles.content,
        { paddingTop: Math.max(insets.top, 16) + 8 },
      ]}
      showsVerticalScrollIndicator={false}
    >
      <FadeView triggerKey="home">
        <BrandHeader
          rightSlot={
            <View style={styles.headerActions}>
              <AccountAvatar
                user={currentUser}
                size={42}
                showSignInPill
                onPress={() =>
                  currentUser
                    ? onNavigateTab('profile')
                    : onOpenAuth('signin')
                }
              />

              <MinimalPressable
                onPress={toggleTheme}
                accessibilityLabel={`Switch to ${theme.isDark ? 'light' : 'dark'} theme`}
                style={[
                  styles.themeButton,
                  {
                    backgroundColor: theme.surfaceSecondary,
                    borderColor: theme.border,
                  },
                ]}
              >
                {theme.isDark ? (
                  <Sun size={18} color={theme.heading} />
                ) : (
                  <Moon size={18} color={theme.heading} />
                )}
              </MinimalPressable>
            </View>
          }
        />

        <View style={styles.greetingBlock}>
          <ModeBadge isDemo={isDemoMode} />
          <Text style={[styles.heroTitle, { color: theme.heading }]}>
            {firstName ? `Welcome, ${firstName}` : 'Know what’s on your plate'}
          </Text>
          <Text style={[styles.heroSubtitle, { color: theme.textSecondary }]}>
            Identify everyday and Goan dishes from a photo and inspect nutrition standardized per 100 grams.
          </Text>
        </View>

        {/* Primary Scan Hero Card */}
        <View
          style={[
            styles.heroCard,
            {
              backgroundColor: theme.isDark ? '#1E352A' : '#245C45',
              borderColor: theme.isDark ? '#2D4D3E' : '#1E4E3A',
              shadowColor: theme.shadowColor,
            },
          ]}
        >
          <View style={styles.heroCardTop}>
            <View
              style={[
                styles.coralPill,
                { backgroundColor: 'rgba(217, 130, 104, 0.22)' },
              ]}
            >
              <View style={[styles.coralDot, { backgroundColor: '#D98268' }]} />
              <Text style={styles.coralPillText}>8 SUPPORTED DISHES</Text>
            </View>
            <FoodIllustration foodId="FOOD007" size={62} />
          </View>

          <Text style={styles.heroCardTitle}>
            Analyze a meal photo
          </Text>
          <Text style={styles.heroCardBody}>
            Use your camera or photo library to preview recognition and per-100g calories, protein, carbs, fat, and fibre.
          </Text>

          <MinimalPressable
            onPress={() => onNavigateTab('scan')}
            accessibilityLabel="Scan a dish"
            style={[
              styles.scanCta,
              {
                backgroundColor: theme.warmCream,
              },
            ]}
          >
            <Camera size={18} color="#245C45" strokeWidth={2.2} />
            <Text style={styles.scanCtaText}>Scan a Dish</Text>
            <ArrowRight size={16} color="#245C45" strokeWidth={2.2} />
          </MinimalPressable>
        </View>

        {/* Quick secondary action to Foods */}
        <MinimalPressable
          onPress={() => onNavigateTab('foods')}
          accessibilityLabel="Browse supported food catalogue"
          style={[
            styles.secondaryBanner,
            {
              backgroundColor: theme.surfaceSecondary,
              borderColor: theme.border,
            },
          ]}
        >
          <View
            style={[
              styles.secondaryIconWrap,
              {
                backgroundColor: theme.isDark ? '#1A2821' : '#FAF7F0',
              },
            ]}
          >
            <UtensilsCrossed size={18} color={theme.heading} />
          </View>
          <View style={styles.secondaryTextCol}>
            <Text style={[styles.secondaryTitle, { color: theme.headingStrong }]}>
              Explore supported foods
            </Text>
            <Text style={[styles.secondarySub, { color: theme.textSecondary }]}>
              Poha, Idli, Dosa, Goan Fish Curry, Sol Kadhi & more
            </Text>
          </View>
          <ArrowRight size={18} color={theme.heading} />
        </MinimalPressable>

        {/* Supported Food Previews */}
        <View style={styles.sectionHeader}>
          <View>
            <Text style={[styles.sectionTitle, { color: theme.heading }]}>
              Featured dishes
            </Text>
            <Text style={[styles.sectionSub, { color: theme.textMuted }]}>
              Values shown per 100 g{isDemoMode ? ' (illustrative)' : ''}
            </Text>
          </View>
          <MinimalPressable
            onPress={() => onNavigateTab('foods')}
            accessibilityLabel="See all supported foods"
            hitSlop={8}
          >
            <Text style={[styles.seeAll, { color: theme.accentText }]}>
              See all →
            </Text>
          </MinimalPressable>
        </View>

        <View style={styles.grid}>
          {featuredFoods.map((food) => (
            <MinimalPressable
              key={food.food_id}
              onPress={() => onSelectFood(food)}
              accessibilityLabel={`View nutrition for ${food.food_name}`}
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
                <FoodIllustration foodId={food.food_id} size={52} />
                <View
                  style={[
                    styles.catChip,
                    { backgroundColor: theme.surfaceSecondary },
                  ]}
                >
                  <Text style={[styles.catChipText, { color: theme.heading }]}>
                    {food.category}
                  </Text>
                </View>
              </View>
              <Text
                style={[styles.tileTitle, { color: theme.headingStrong }]}
                numberOfLines={1}
              >
                {food.food_name}
              </Text>
              <Text style={[styles.tileMeta, { color: theme.textMuted }]}>
                {food.nutrition?.calories_kcal_per_100g != null
                  ? `${Math.round(food.nutrition.calories_kcal_per_100g)} kcal / 100 g`
                  : 'Tap for details'}
              </Text>
            </MinimalPressable>
          ))}
        </View>

        {/* Honest informational note */}
        <View
          style={[
            styles.noteBox,
            {
              backgroundColor: theme.surfaceMuted,
              borderColor: theme.border,
            },
          ]}
        >
          <Text style={[styles.noteText, { color: theme.textSecondary }]}>
            NutriGoa provides per-100g dish reference information and is not a medical or dietary advice tool.
          </Text>
        </View>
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
  themeButton: {
    width: 42,
    height: 42,
    borderRadius: RADII.pill,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  avatarButton: {
    width: 42,
    height: 42,
    borderRadius: RADII.pill,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarText: {
    fontFamily: FONT_SERIF,
    fontSize: 17,
    fontWeight: '700',
  },
  signInPill: {
    flexDirection: 'row',
    alignItems: 'center',
    height: 42,
    paddingHorizontal: 13,
    borderRadius: RADII.pill,
    borderWidth: 1,
    gap: 6,
  },
  signInPillText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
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
  heroCard: {
    borderRadius: RADII.xl,
    padding: 20,
    borderWidth: 1,
    marginBottom: 14,
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.1,
    shadowRadius: 14,
    elevation: 3,
  },
  heroCardTop: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    marginBottom: 8,
  },
  coralPill: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.pill,
    gap: 6,
  },
  coralDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  coralPillText: {
    fontFamily: FONT_SANS,
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.8,
    color: '#FAF7F0',
  },
  heroCardTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 22,
    fontWeight: '700',
    color: '#FAF7F0',
    marginBottom: 6,
  },
  heroCardBody: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    lineHeight: 19,
    color: '#DDE9DF',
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
    color: '#245C45',
  },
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
    marginTop: 2,
  },
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    marginBottom: 12,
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
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    gap: 12,
    marginBottom: 18,
  },
  foodTile: {
    width: '48%',
    borderRadius: RADII.lg,
    padding: 14,
    borderWidth: 1,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 1,
  },
  tileTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    marginBottom: 10,
  },
  catChip: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: RADII.pill,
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
    marginBottom: 3,
  },
  tileMeta: {
    fontFamily: FONT_SANS,
    fontSize: 12,
  },
  noteBox: {
    borderRadius: RADII.md,
    padding: 12,
    borderWidth: 1,
  },
  noteText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
    textAlign: 'center',
  },
});
