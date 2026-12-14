import React from 'react';
import {
  Image,
  Modal,
  ScrollView,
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

/**
 * Full-screen result and nutrition detail modal.
 * Handles recognized dishes, low-confidence warnings, unsupported dishes,
 * and missing nutrition rows honestly.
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

  if (!result) {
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

  const hasConfidence =
    typeof confidence === 'number' && confidence >= 0 && confidence <= 1;

  const isLowConfidence = status === 'low_confidence';
  const isUnsupported = status === 'unsupported';
  const isMissingNutrition = status === 'missing_nutrition';

  const statusTone = isUnsupported
    ? {
        bg: theme.statusErrorSoft,
        border: theme.statusError,
        color: theme.statusError,
        title: 'Dish not recognized',
        Icon: HelpCircle,
      }
    : isLowConfidence
      ? {
          bg: theme.statusWarningSoft,
          border: theme.statusWarning,
          color: theme.statusWarning,
          title: 'Low confidence match',
          Icon: AlertTriangle,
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

  const StatusIcon = statusTone.Icon;

  return (
    <Modal
      visible={visible}
      animationType="fade"
      onRequestClose={onClose}
      statusBarTranslucent
    >
      <View
        style={[
          styles.modalRoot,
          {
            backgroundColor: theme.background,
            paddingTop: Math.max(insets.top, 16) + 4,
          },
        ]}
      >
        {/* Top Modal Bar */}
        <View style={[styles.topBar, { borderBottomColor: theme.border }]}>
          <ModeBadge isDemo={isDemo} compact />
          <MinimalPressable
            onPress={onClose}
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

        <ScrollView
          contentContainerStyle={[
            styles.scrollContent,
            { paddingBottom: Math.max(insets.bottom, 20) + 16 },
          ]}
          showsVerticalScrollIndicator={false}
        >
          <FadeView triggerKey={`${food?.food_id || status}-${imageUri || ''}`}>
            {/* Status Banner */}
            <View
              style={[
                styles.statusBanner,
                {
                  backgroundColor: statusTone.bg,
                  borderColor: statusTone.border,
                },
              ]}
            >
              <StatusIcon size={18} color={statusTone.color} />
              <View style={styles.statusTextCol}>
                <Text style={[styles.statusTitle, { color: theme.headingStrong }]}>
                  {statusTone.title}
                </Text>
                {message ? (
                  <Text style={[styles.statusDesc, { color: theme.textSecondary }]}>
                    {message}
                  </Text>
                ) : isDemo ? (
                  <Text style={[styles.statusDesc, { color: theme.textSecondary }]}>
                    Local illustrative record shown. Connect the FastAPI + PostgreSQL backend for real ML recognition and verified nutrition.
                  </Text>
                ) : null}
              </View>
            </View>

            {/* Photo / Artwork Header */}
            <View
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
                {imageUri ? (
                  <Image
                    source={{ uri: imageUri }}
                    style={styles.capturedThumb}
                    resizeMode="cover"
                  />
                ) : food ? (
                  <FoodIllustration foodId={food.food_id} size={76} />
                ) : (
                  <View
                    style={[
                      styles.unknownCircle,
                      { backgroundColor: theme.surfaceSecondary },
                    ]}
                  >
                    <HelpCircle size={32} color={theme.heading} />
                  </View>
                )}

                <View style={styles.dishHeaderCol}>
                  {food ? (
                    <>
                      <View style={styles.pillRow}>
                        <View
                          style={[
                            styles.catPill,
                            { backgroundColor: theme.surfaceSecondary },
                          ]}
                        >
                          <Text
                            style={[styles.catPillText, { color: theme.heading }]}
                          >
                            {food.category}
                          </Text>
                        </View>
                        <Text
                          style={[styles.foodIdText, { color: theme.textMuted }]}
                        >
                          {food.food_id}
                        </Text>
                      </View>
                      <Text
                        style={[styles.dishName, { color: theme.headingStrong }]}
                      >
                        {food.food_name}
                      </Text>
                    </>
                  ) : (
                    <>
                      <Text
                        style={[styles.dishName, { color: theme.headingStrong }]}
                      >
                        Unsupported Dish
                      </Text>
                      <Text
                        style={[
                          styles.unknownHint,
                          { color: theme.textSecondary },
                        ]}
                      >
                        Currently covers 8 everyday & Goan dishes.
                      </Text>
                    </>
                  )}
                </View>
              </View>

              {/* Confidence Row (when coming from Scan, not Catalogue) */}
              {!fromCatalogue ? (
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
                        color: hasConfidence
                          ? isLowConfidence
                            ? theme.statusWarning
                            : theme.statusSuccess
                          : theme.textMuted,
                      },
                    ]}
                  >
                    {hasConfidence
                      ? `${Math.round(confidence * 100)}%`
                      : 'Unavailable (Demo Mode)'}
                  </Text>
                </View>
              ) : null}

              {food?.preparation_description ? (
                <View style={styles.prepBlock}>
                  <Text
                    style={[styles.prepLabel, { color: theme.textMuted }]}
                  >
                    PREPARATION VARIANT
                  </Text>
                  <Text
                    style={[styles.prepText, { color: theme.textSecondary }]}
                  >
                    {food.preparation_description}
                  </Text>
                </View>
              ) : null}
            </View>

            {/* Nutrition Card or Missing-Data Notice */}
            {!isUnsupported && nutrition && !isLowConfidence ? (
              <NutritionCard nutrition={nutrition} isDemo={isDemo} />
            ) : !isUnsupported && isLowConfidence ? (
              <View
                style={[
                  styles.noticeCard,
                  {
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              >
                <Text
                  style={[styles.noticeTitle, { color: theme.headingStrong }]}
                >
                  Nutrition hidden for low-confidence result
                </Text>
                <Text
                  style={[styles.noticeBody, { color: theme.textSecondary }]}
                >
                  Because confidence is uncertain, NutriGoa avoids displaying nutrition numbers as if confirmed. Retake a clearer photo or pick the dish manually from Supported Foods.
                </Text>
              </View>
            ) : isMissingNutrition ? (
              <View
                style={[
                  styles.noticeCard,
                  {
                    backgroundColor: theme.surface,
                    borderColor: theme.border,
                  },
                ]}
              >
                <Text
                  style={[styles.noticeTitle, { color: theme.headingStrong }]}
                >
                  Nutrition record unavailable
                </Text>
                <Text
                  style={[styles.noticeBody, { color: theme.textSecondary }]}
                >
                  This dish exists in the catalogue, but its per-100g nutrition row has not been seeded yet.
                </Text>
              </View>
            ) : null}

            {/* Recovery / Next Actions */}
            <View style={styles.actionsCol}>
              <MinimalPressable
                onPress={onScanAnother}
                style={[styles.primaryBtn, { backgroundColor: theme.primary }]}
              >
                <Camera size={18} color={theme.onPrimary} />
                <Text style={[styles.primaryBtnText, { color: theme.onPrimary }]}>
                  {fromCatalogue ? 'Scan a Dish Photo' : 'Scan Another Dish'}
                </Text>
              </MinimalPressable>

              <MinimalPressable
                onPress={onBrowseFoods}
                style={[
                  styles.secondaryBtn,
                  {
                    backgroundColor: theme.surfaceSecondary,
                    borderColor: theme.borderStrong,
                  },
                ]}
              >
                <UtensilsCrossed size={17} color={theme.heading} />
                <Text
                  style={[styles.secondaryBtnText, { color: theme.heading }]}
                >
                  Browse Supported Foods
                </Text>
              </MinimalPressable>
            </View>
          </FadeView>
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  modalRoot: {
    flex: 1,
  },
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
  dishCard: {
    borderRadius: RADII.xl,
    padding: 16,
    borderWidth: 1,
    gap: 14,
    marginBottom: 14,
    shadowOffset: { width: 0, height: 6 },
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
  pillRow: {
    flexDirection: 'row',
    alignItems: 'center',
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
  },
  confidenceBox: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 13,
    paddingVertical: 10,
    borderRadius: RADII.md,
    borderWidth: 1,
  },
  confidenceLabel: {
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    fontWeight: '600',
  },
  confidenceValue: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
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
