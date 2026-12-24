import { ScrollSurface, ScrollSection } from '../components/ScrollSurface';

import React from 'react';
import {
  Image,
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  Modal,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  HelpCircle,
  UtensilsCrossed,
  X,
} from 'lucide-react-native';

import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { ModeBadge } from '../components/BrandMark';
import { FoodIllustration } from '../components/FoodIllustration';
import { FadeView, MinimalPressable } from '../components/Motion';
import { NutritionCard } from '../components/NutritionCard';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';
import { CONFIDENCE_THRESHOLD } from '../services/api';

/**
 * Full-screen result and nutrition detail modal.
 *
 * Supports:
 * - Catalogue nutrition details
 * - Successful food recognition
 * - Low-confidence recognition
 * - Unsupported dishes
 * - Missing nutrition records
 * - Demo and live modes
 * - Portion reset when reopening
 * - Keyboard handling
 */
export function ResultModal({
  visible,
  result,
  onClose,
  onScanAnother,
  onBrowseFoods,
}) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();

  // Unmount modal content when closed.
  // This resets the NutritionCard portion state.
  if (!visible || !result) {
    return null;
  }

  const {
    status = 'recognized',
    isDemo = true,
    food = null,
    confidence = null,
    nutrition = null,
    imageUri = null,
    message = null,
    fromCatalogue = false,
  } = result;

  // Recognition state validation
  const hasConfidence =
    typeof confidence === 'number' &&
    Number.isFinite(confidence) &&
    confidence >= 0 &&
    confidence <= 1;

  const isUnsupported = status === 'unsupported';

  const isFailure = ![
    'recognized',
    'missing_nutrition',
    'low_confidence',
    'unsupported',
  ].includes(status);

  const isLowConfidence =
    status === 'low_confidence' ||
    (
      !fromCatalogue &&
      !isDemo &&
      hasConfidence &&
      confidence < CONFIDENCE_THRESHOLD
    );

  const isUncertain =
    !fromCatalogue &&
    !isDemo &&
    !hasConfidence &&
    !isUnsupported &&
    !isFailure;

  const isMissingNutrition =
    status === 'missing_nutrition' || !nutrition;

  // Never display nutrition for unsupported,
  // failed or uncertain recognition results.
  const canShowNutrition = Boolean(
    food &&
    nutrition &&
    !isUnsupported &&
    !isFailure &&
    !isLowConfidence &&
    !isUncertain &&
    status !== 'missing_nutrition'
  );

  // Warning banner theme
  const warningTone = {
    bg: theme.statusWarningSoft,
    border: theme.statusWarning,
    color: theme.statusWarning,
    Icon: AlertTriangle,
  };

  // Determine appropriate result banner.
  const statusTone =
    isFailure || isUnsupported
      ? {
          bg: theme.statusErrorSoft,
          border: theme.statusError,
          color: theme.statusError,
          title: isUnsupported
            ? 'Dish not recognized'
            : 'Analysis unavailable',
          Icon: HelpCircle,
        }
      : isLowConfidence || isUncertain
        ? {
            ...warningTone,
            title: isLowConfidence
              ? 'Low confidence match'
              : 'Recognition confidence unavailable',
          }
        : isMissingNutrition
          ? {
              ...warningTone,
              title: 'Nutrition unavailable',
            }
          : {
              bg: theme.statusSuccessSoft,
              border: theme.borderStrong,
              color: theme.statusSuccess,
              title: fromCatalogue
                ? 'Catalogue Nutrition Record'
                : isDemo
                  ? 'Demo Preview Match'
                  : 'Dish Recognized',
              Icon: CheckCircle2,
            };

  // User-facing status description
  const statusMessage =
    isMissingNutrition &&
    !isUnsupported &&
    !isFailure &&
    !isLowConfidence &&
    !isUncertain
      ? 'Reference nutrition is currently unavailable for this dish.'
      : typeof message === 'string' && message.trim()
        ? message
        : isDemo
          ? 'Illustrative demo preview. These values are not verified nutrition data.'
          : null;

  const StatusIcon = statusTone.Icon;

  // Dismiss keyboard before closing or navigating.
  const closeResult = () => {
    Keyboard.dismiss();
    onClose?.();
  };

  const scanAnother = () => {
    Keyboard.dismiss();
    onScanAnother?.();
  };

  const browseFoods = () => {
    Keyboard.dismiss();
    onBrowseFoods?.();
  };

  return (
    <Modal
      visible={visible}
      animationType="fade"
      onRequestClose={closeResult}
      statusBarTranslucent
    >
      <KeyboardAvoidingView
        behavior={
          Platform.OS === 'ios' ? 'padding' : undefined
        }
        style={[
          styles.modalRoot,
          {
            backgroundColor: theme.background,
            paddingTop: Math.max(insets.top, 16) + 4,
          },
        ]}
      >
        {/* Top Modal Bar */}
        <View
          style={[
            styles.topBar,
            { borderBottomColor: theme.border },
          ]}
        >
          <ModeBadge isDemo={isDemo} compact />

          <MinimalPressable
            onPress={closeResult}
            accessibilityLabel="Close result"
            style={[
              styles.closeBtn,
              {
                backgroundColor: theme.surfaceSecondary,
                borderColor: theme.border,
              },
            ]}
          >
            <X size={18} color={theme.heading} />
          </MinimalPressable>
        </View>

        {/* Scrollable Result Content */}
        <ScrollSurface keyboardAware
          contentContainerStyle={[
            styles.scrollContent,
            {
              paddingBottom:
                Math.max(insets.bottom, 20) + 16,
            },
          ]}
          keyboardShouldPersistTaps="handled"
          keyboardDismissMode="none"
          showsVerticalScrollIndicator={false}
        >
          <FadeView
            triggerKey={
              `${food?.food_id || status}-${imageUri || ''}`
            }
          >
            {/* Status Banner */}
            <ScrollSection hero
              style={[
                styles.statusBanner,
                {
                  backgroundColor: statusTone.bg,
                  borderColor: statusTone.border,
                },
              ]}
            >
              <StatusIcon
                size={18}
                color={statusTone.color}
              />

              <View style={styles.statusTextCol}>
                <Text
                  style={[
                    styles.statusTitle,
                    { color: theme.headingStrong },
                  ]}
                >
                  {statusTone.title}
                </Text>

                {statusMessage ? (
                  <Text
                    style={[
                      styles.statusDesc,
                      { color: theme.textSecondary },
                    ]}
                  >
                    {statusMessage}
                  </Text>
                ) : null}
              </View>
            </ScrollSection>

            {/* Dish Information Card */}
            <ScrollSection
              style={[
                styles.dishCard,
                {
                  backgroundColor: theme.surface,
                  borderColor: theme.border,
                  shadowColor: theme.shadowColor,
                },
              ]}
            >
              <View style={styles.dishVisualRow}>
                {/* Captured photo or food illustration */}
                {imageUri ? (
                  <Image
                    source={{ uri: imageUri }}
                    style={styles.capturedThumb}
                    resizeMode="cover"
                  />
                ) : food ? (
                  <FoodIllustration
                    foodId={food.food_id}
                    size={76}
                  />
                ) : (
                  <View
                    style={[
                      styles.unknownCircle,
                      {
                        backgroundColor:
                          theme.surfaceSecondary,
                      },
                    ]}
                  >
                    <HelpCircle
                      size={32}
                      color={theme.heading}
                    />
                  </View>
                )}

                {/* Food Name and Category */}
                <View style={styles.dishHeaderCol}>
                  {food ? (
                    <>
                      <View style={styles.pillRow}>
                        <View
                          style={[
                            styles.catPill,
                            {
                              backgroundColor:
                                theme.surfaceSecondary,
                            },
                          ]}
                        >
                          <Text
                            style={[
                              styles.catPillText,
                              { color: theme.heading },
                            ]}
                          >
                            {food.category}
                          </Text>
                        </View>

                        <Text
                          style={[
                            styles.foodIdText,
                            { color: theme.textMuted },
                          ]}
                        >
                          {food.food_id}
                        </Text>
                      </View>

                      <Text
                        style={[
                          styles.dishName,
                          { color: theme.headingStrong },
                        ]}
                      >
                        {food.food_name}
                      </Text>
                    </>
                  ) : (
                    <>
                      <Text
                        style={[
                          styles.dishName,
                          { color: theme.headingStrong },
                        ]}
                      >
                        {isFailure
                          ? 'Analysis unavailable'
                          : 'Unsupported Dish'}
                      </Text>

                      <Text
                        style={[
                          styles.unknownHint,
                          { color: theme.textSecondary },
                        ]}
                      >
                        Browse Supported Foods to see
                        the current catalogue.
                      </Text>
                    </>
                  )}
                </View>
              </View>

              {/* Recognition Confidence */}
              {!fromCatalogue &&
              !isFailure &&
              !isUnsupported ? (
                <View
                  style={[
                    styles.confidenceBox,
                    {
                      backgroundColor: theme.surfaceMuted,
                      borderColor: theme.border,
                    },
                  ]}
                >
                  <Text
                    style={[
                      styles.confidenceLabel,
                      { color: theme.textSecondary },
                    ]}
                  >
                    Recognition Confidence
                  </Text>

                  <Text
                    style={[
                      styles.confidenceValue,
                      {
                        color:
                          hasConfidence && !isDemo
                            ? isLowConfidence
                              ? theme.statusWarning
                              : theme.statusSuccess
                            : theme.textMuted,
                      },
                    ]}
                  >
                    {isDemo
                      ? 'Not measured (demo)'
                      : hasConfidence
                        ? `${Math.round(confidence * 100)}%`
                        : 'Unavailable'}
                  </Text>
                </View>
              ) : null}

              {/* Preparation Variant */}
              {food?.preparation_description ? (
                <View style={styles.prepBlock}>
                  <Text
                    style={[
                      styles.prepLabel,
                      { color: theme.textMuted },
                    ]}
                  >
                    PREPARATION VARIANT
                  </Text>

                  <Text
                    style={[
                      styles.prepText,
                      { color: theme.textSecondary },
                    ]}
                  >
                    {food.preparation_description}
                  </Text>
                </View>
              ) : null}
            </ScrollSection>

            {/* Nutrition Card */}
            {canShowNutrition ? (
              <ScrollSection>
              <NutritionCard
                key={
                  `${food.food_id}-${isDemo}-${fromCatalogue}-${imageUri || ''}`
                }
                nutrition={nutrition}
                isDemo={isDemo}
              />
              </ScrollSection>
            ) : !isUnsupported &&
              !isFailure &&
              (isLowConfidence || isUncertain) ? (
              /* Uncertain Recognition Notice */
              <ScrollSection
                style={[
                  styles.noticeCard,
                  {
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.noticeTitle,
                    { color: theme.headingStrong },
                  ]}
                >
                  Nutrition hidden for uncertain recognition
                </Text>

                <Text
                  style={[
                    styles.noticeBody,
                    { color: theme.textSecondary },
                  ]}
                >
                  Because recognition confidence is uncertain,
                  NutriGoa avoids displaying nutrition numbers
                  as if the dish were confirmed. Retake a
                  clearer photo or pick the dish manually
                  from Supported Foods.
                </Text>
              </ScrollSection>
            ) : !isUnsupported &&
              !isFailure &&
              isMissingNutrition ? (
              /* Missing Nutrition Notice */
              <ScrollSection
                style={[
                  styles.noticeCard,
                  {
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.noticeTitle,
                    { color: theme.headingStrong },
                  ]}
                >
                  Nutrition record unavailable
                </Text>

                <Text
                  style={[
                    styles.noticeBody,
                    { color: theme.textSecondary },
                  ]}
                >
                  Reference nutrition for this dish is not
                  available right now. You can browse other
                  supported dishes or try again later.
                </Text>
              </ScrollSection>
            ) : null}

            {/* Recovery and Navigation Actions */}
            <ScrollSection style={styles.actionsCol}>
              {/* Scan Another Dish */}
              <MinimalPressable
                onPress={scanAnother}
                accessibilityLabel={
                  fromCatalogue
                    ? 'Scan a dish photo'
                    : 'Scan another dish'
                }
                style={[
                  styles.primaryBtn,
                  { backgroundColor: theme.primary },
                ]}
              >
                <Camera
                  size={18}
                  color={theme.onPrimary}
                />

                <Text
                  style={[
                    styles.primaryBtnText,
                    { color: theme.onPrimary },
                  ]}
                >
                  {fromCatalogue
                    ? 'Scan a Dish Photo'
                    : 'Scan Another Dish'}
                </Text>
              </MinimalPressable>

              {/* Browse Supported Foods */}
              <MinimalPressable
                onPress={browseFoods}
                accessibilityLabel="Browse supported foods"
                style={[
                  styles.secondaryBtn,
                  {
                    backgroundColor:
                      theme.surfaceSecondary,
                    borderColor: theme.borderStrong,
                  },
                ]}
              >
                <UtensilsCrossed
                  size={17}
                  color={theme.heading}
                />

                <Text
                  style={[
                    styles.secondaryBtnText,
                    { color: theme.heading },
                  ]}
                >
                  Browse Supported Foods
                </Text>
              </MinimalPressable>
            </ScrollSection>
          </FadeView>
        </ScrollSurface>
      </KeyboardAvoidingView>
    </Modal>
  );
}

// Component Styles
const styles = StyleSheet.create({
  modalRoot: {
    flex: 1,
  },

  // Top modal bar
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingBottom: 12,
    borderBottomWidth: 1,
  },

  closeBtn: {
    width: 38,
    height: 38,
    borderRadius: RADII.pill,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },

  scrollContent: {
    padding: 20,
    gap: 16,
  },

  // Status banner
  statusBanner: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    padding: 14,
    borderRadius: RADII.lg,
    borderWidth: 1,
    gap: 10,
    marginBottom: 14,
  },

  statusTextCol: {
    flex: 1,
    gap: 3,
  },

  statusTitle: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '700',
  },

  statusDesc: {
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    lineHeight: 18,
  },

  // Dish information card
  dishCard: {
    borderRadius: RADII.xl,
    padding: 16,
    borderWidth: 1,
    gap: 14,
    marginBottom: 14,
    shadowOffset: {
      width: 0,
      height: 6,
    },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 2,
  },

  dishVisualRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
  },

  capturedThumb: {
    width: 78,
    height: 78,
    borderRadius: RADII.lg,
  },

  unknownCircle: {
    width: 76,
    height: 76,
    borderRadius: 38,
    alignItems: 'center',
    justifyContent: 'center',
  },

  dishHeaderCol: {
    flex: 1,
    gap: 5,
  },

  // Food category and ID
  pillRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 8,
  },

  catPill: {
    paddingHorizontal: 9,
    paddingVertical: 3,
    borderRadius: RADII.pill,
  },

  catPillText: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    fontWeight: '700',
  },

  foodIdText: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    fontWeight: '600',
  },

  dishName: {
    fontFamily: FONT_SERIF,
    fontSize: 24,
    fontWeight: '700',
  },

  unknownHint: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 18,
  },

  // Recognition confidence
  confidenceBox: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 13,
    paddingVertical: 10,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 8,
  },

  confidenceLabel: {
    flexShrink: 1,
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    fontWeight: '600',
  },

  confidenceValue: {
    flexShrink: 1,
    textAlign: 'right',
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },

  // Preparation description
  prepBlock: {
    gap: 4,
  },

  prepLabel: {
    fontFamily: FONT_SANS,
    fontSize: 10.5,
    fontWeight: '700',
    letterSpacing: 0.9,
  },

  prepText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 19,
  },

  // Missing nutrition and warning notices
  noticeCard: {
    borderRadius: RADII.lg,
    padding: 16,
    borderWidth: 1,
    gap: 6,
  },

  noticeTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 17,
    fontWeight: '700',
  },

  noticeBody: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 19,
  },

  // Action buttons
  actionsCol: {
    gap: 10,
    marginTop: 16,
  },

  primaryBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 15,
    borderRadius: RADII.md,
    gap: 8,
  },

  primaryBtnText: {
    fontFamily: FONT_SANS,
    fontSize: 15,
    fontWeight: '700',
  },

  secondaryBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 14,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 8,
  },

  secondaryBtnText: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '700',
  },
});
