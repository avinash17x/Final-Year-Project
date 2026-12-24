import { ScrollSurface, ScrollSection } from '../components/ScrollSurface';
import React, { useEffect, useRef, useState } from 'react';
import {
  Image,
  Linking,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import {
  AlertCircle,
  Camera,
  Image as ImageIcon,
  RefreshCw,
  Sparkles,
  Trash2,
} from 'lucide-react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AccountAvatar } from '../components/AccountAvatar';
import { BotanicalLoader } from '../components/BotanicalLoader';
import { ModeBadge } from '../components/BrandMark';
import { FadeView, MinimalPressable } from '../components/Motion';
import { INITIAL_FOODS } from '../data/foods';
import { analyzeFoodImage, validateSelectedImage } from '../services/api';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';

const DEMO_SCENARIOS = [
  { key: 'recognized', label: 'Match Dish' },
  { key: 'low_confidence', label: 'Low Confidence' },
  { key: 'unknown', label: 'Unsupported' },
];

export function ScanScreen({
  isDemoMode,
  apiBaseUrl,
  currentUser,
  onNavigateTab,
  onAnalysisComplete,
}) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();

  const [selectedAsset, setSelectedAsset] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [errorState, setErrorState] = useState(null); // { type, message }
  const [demoScenario, setDemoScenario] = useState('recognized');
  const [demoFoodId, setDemoFoodId] = useState('FOOD001');

  const abortRef = useRef(null);
  const mountedRef = useRef(true);

  // Cancel active analysis when leaving the screen.
  useEffect(() => {
    mountedRef.current = true;

    return () => {
      mountedRef.current = false;

      const controller = abortRef.current;
      abortRef.current = null;

      controller?.abort();
    };
  }, []);

  const cancelPendingRequest = () => {
    const controller = abortRef.current;

    // Invalidate the request before cancelling it.
    abortRef.current = null;

    controller?.abort();

    if (mountedRef.current) {
      setIsAnalyzing(false);
    }
  };

  const handleAssetPicked = (result) => {
    if (
      !mountedRef.current ||
      !result ||
      result.canceled
    ) {
      return;
    }

    const asset = result.assets?.[0];
    const check = validateSelectedImage(asset);

    cancelPendingRequest();

    if (!check.valid) {
      setSelectedAsset(null);

      setErrorState({
        type: 'invalid',
        message: check.message,
      });

      return;
    }

    setErrorState(null);
    setSelectedAsset(asset);
  };

  const handleTakePhoto = async () => {
    if (!mountedRef.current || abortRef.current) {
      return;
    }

    setErrorState(null);

    try {
      const perm =
        await ImagePicker.requestCameraPermissionsAsync();

      if (!mountedRef.current) {
        return;
      }

      if (!perm.granted) {
        setErrorState({
          type: 'permission',
          message:
            'Camera permission was denied. Allow camera access in device settings or choose a photo from your library.',
        });

        return;
      }

      const result = await ImagePicker.launchCameraAsync({
        mediaTypes: ['images'],
        allowsEditing: true,
        aspect: [4, 3],
        quality: 0.85,
      });

      if (!mountedRef.current) {
        return;
      }

      handleAssetPicked(result);
    } catch {
      if (!mountedRef.current) {
        return;
      }

      setErrorState({
        type: 'picker',
        message:
          'Camera could not be opened on this device. Try selecting from your photo library.',
      });
    }
  };

  const handlePickFromGallery = async () => {
    if (!mountedRef.current || abortRef.current) {
      return;
    }

    setErrorState(null);

    try {
      const perm =
        await ImagePicker.requestMediaLibraryPermissionsAsync();

      if (!mountedRef.current) {
        return;
      }

      if (!perm.granted) {
        setErrorState({
          type: 'permission',
          message:
            'Photo library permission was denied. Allow photo access in settings to choose an image.',
        });

        return;
      }

      const result =
        await ImagePicker.launchImageLibraryAsync({
          mediaTypes: ['images'],
          allowsEditing: true,
          aspect: [4, 3],
          quality: 0.85,
        });

      if (!mountedRef.current) {
        return;
      }

      handleAssetPicked(result);
    } catch {
      if (!mountedRef.current) {
        return;
      }

      setErrorState({
        type: 'picker',
        message:
          'Could not open your photo library. Please try again.',
      });
    }
  };

  const handleClearImage = () => {
    cancelPendingRequest();
    setSelectedAsset(null);
    setErrorState(null);
  };


  const handleAnalyze = async () => {
    if (
      !mountedRef.current ||
      !selectedAsset ||
      isAnalyzing ||
      abortRef.current
    ) {
      return;
    }

    const asset = selectedAsset;
    const validation = validateSelectedImage(asset);

    if (!validation.valid) {
      setErrorState({
        type: 'invalid',
        message: validation.message,
      });

      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setErrorState(null);
    setIsAnalyzing(true);

    const isCurrentRequest = () =>
      mountedRef.current &&
      abortRef.current === controller &&
      !controller.signal.aborted;

    try {
      const outcome = await analyzeFoodImage(asset, {
        useDemoMode: isDemoMode,
        baseUrl: apiBaseUrl,
        demoScenario,
        demoFoodId,
        signal: controller.signal,
      });

      if (!isCurrentRequest()) {
        return;
      }

      if (!outcome || typeof outcome.status !== 'string') {
        setErrorState({
          type: 'api',
          message:
            'Received an invalid analysis result. Please try again.',
        });

        return;
      }

      if (outcome.status === 'cancelled') {
        return;
      }

      if (
        outcome.status === 'invalid_image' ||
        outcome.status === 'error'
      ) {
        setErrorState({
          type: 'api',
          message:
            outcome.message ||
            'Image analysis failed. Please try again.',
        });

        return;
      }

      const supportedStatuses = [
        'recognized',
        'low_confidence',
        'missing_nutrition',
        'unsupported',
      ];

      if (!supportedStatuses.includes(outcome.status)) {
        setErrorState({
          type: 'api',
          message: 'Received an unexpected analysis result.',
        });

        return;
      }

      onAnalysisComplete({
        ...outcome,
        imageUri: asset.uri,
      });
    } catch {
      if (!isCurrentRequest()) {
        return;
      }

      setErrorState({
        type: 'api',
        message:
          'An unexpected analysis error occurred. Please try again.',
      });
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;

        if (mountedRef.current) {
          setIsAnalyzing(false);
        }
      }
    }
  };


  return (
    <ScrollSurface
      style={[styles.container, { backgroundColor: theme.background }]}
      contentContainerStyle={[
        styles.content,
        { paddingTop: Math.max(insets.top, 16) + 8 },
      ]}
      showsVerticalScrollIndicator={false}
    >
      <FadeView triggerKey="scan">
        <ScrollSection hero style={styles.header}>
          <View style={styles.headerTopRow}>
            <ModeBadge isDemo={isDemoMode} />
            <AccountAvatar
              user={currentUser}
              size={38}
              onPress={() => onNavigateTab?.('profile')}
            />
          </View>
          <Text style={[styles.title, { color: theme.heading }]}>
            Scan a Dish
          </Text>
          <Text style={[styles.subtitle, { color: theme.textSecondary }]}>
            Capture or choose a clear, top-down photo of a single dish to check per-100g nutrition.
          </Text>
        </ScrollSection>

        {/* Image Preview / Empty Dropzone */}
        <ScrollSection
          style={[
            styles.previewCard,
            {
              backgroundColor: theme.surface,
              borderColor: errorState ? theme.statusError : theme.border,
              shadowColor: theme.shadowColor,
            },
          ]}
        >
          {selectedAsset ? (
            <>
              <View style={styles.imageFrame}>
                <Image
                  source={{ uri: selectedAsset.uri }}
                  style={styles.previewImage}
                  resizeMode="cover"
                />
                {isAnalyzing ? (
                  <View
                    style={[
                      styles.processingOverlay,
                      { backgroundColor: theme.overlay },
                    ]}
                  >
                    <BotanicalLoader
                      size="md"
                      tone="overlay"
                      label={
                        isDemoMode
                          ? 'Preparing demo preview…'
                          : 'Analyzing dish via NutriGoa API…'
                      }
                    />
                    <MinimalPressable
                      onPress={cancelPendingRequest}
                      style={styles.cancelPill}
                    >
                      <Text style={styles.cancelPillText}>Cancel</Text>
                    </MinimalPressable>
                  </View>
                ) : null}
              </View>

              <View style={styles.previewActionsRow}>
                <MinimalPressable
                  onPress={handlePickFromGallery}
                  disabled={isAnalyzing}
                  style={[
                    styles.secondaryActionBtn,
                    {
                      backgroundColor: theme.surfaceSecondary,
                      opacity: isAnalyzing ? 0.5 : 1,
                    },
                  ]}
                >
                  <RefreshCw size={15} color={theme.heading} />
                  <Text
                    style={[
                      styles.secondaryActionText,
                      { color: theme.heading },
                    ]}
                  >
                    Replace Photo
                  </Text>
                </MinimalPressable>

                <MinimalPressable
                  onPress={handleClearImage}
                  style={[
                    styles.removeBtn,
                    {
                      backgroundColor: theme.surfaceMuted,
                      borderColor: theme.border,
                    },
                  ]}
                >
                  <Trash2 size={15} color={theme.textSecondary} />
                  <Text
                    style={[
                      styles.removeBtnText,
                      { color: theme.textSecondary },
                    ]}
                  >
                    Remove
                  </Text>
                </MinimalPressable>
              </View>
            </>
          ) : (
            <View
              style={[
                styles.emptyPreview,
                { backgroundColor: theme.surfaceTinted },
              ]}
            >
              <View
                style={[
                  styles.emptyIconCircle,
                  { backgroundColor: theme.surfaceSecondary },
                ]}
              >
                <Camera size={28} color={theme.heading} />
              </View>
              <Text style={[styles.emptyTitle, { color: theme.headingStrong }]}>
                No dish photo selected
              </Text>
              <Text style={[styles.emptyDesc, { color: theme.textSecondary }]}>
                Permissions are requested only when you tap Camera or Gallery below.
              </Text>
            </View>
          )}
        </ScrollSection>

        {/* Camera & Gallery Picker Buttons */}
        <ScrollSection style={styles.sourceButtonsRow}>
          <MinimalPressable
            onPress={handleTakePhoto}
            disabled={isAnalyzing}
            style={[
              styles.sourceBtn,
              {
                backgroundColor: theme.surfaceSecondary,
                borderColor: theme.borderStrong,
                opacity: isAnalyzing ? 0.55 : 1,
              },
            ]}
          >
            <Camera size={18} color={theme.heading} />
            <Text style={[styles.sourceBtnText, { color: theme.heading }]}>
              Camera
            </Text>
          </MinimalPressable>

          <MinimalPressable
            onPress={handlePickFromGallery}
            disabled={isAnalyzing}
            style={[
              styles.sourceBtn,
              {
                backgroundColor: theme.surfaceSecondary,
                borderColor: theme.borderStrong,
                opacity: isAnalyzing ? 0.55 : 1,
              },
            ]}
          >
            <ImageIcon size={18} color={theme.heading} />
            <Text style={[styles.sourceBtnText, { color: theme.heading }]}>
              Photo Library
            </Text>
          </MinimalPressable>
        </ScrollSection>

        {/* Inline Error Feedback */}
        {errorState ? (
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
            <View style={styles.errorTextCol}>
              <Text style={[styles.errorMessage, { color: theme.text }]}>
                {errorState.message}
              </Text>
              {errorState.type === 'permission' ? (
                <MinimalPressable
                  onPress={() => Linking.openSettings?.()}
                  style={styles.settingsLinkWrap}
                >
                  <Text
                    style={[styles.settingsLink, { color: theme.statusError }]}
                  >
                    Open Device Settings →
                  </Text>
                </MinimalPressable>
              ) : null}
            </View>
          </View>
        ) : null}

        {/* Primary Analyze CTA */}
        <MinimalPressable
          onPress={handleAnalyze}
          disabled={!selectedAsset || isAnalyzing}
          accessibilityLabel="Analyze selected dish"
          style={[
            styles.analyzeBtn,
            {
              backgroundColor:
                selectedAsset && !isAnalyzing
                  ? theme.primary
                  : theme.surfaceMuted,
              borderColor:
                selectedAsset && !isAnalyzing ? theme.primary : theme.border,
            },
          ]}
        >
          <Sparkles
            size={18}
            color={
              selectedAsset && !isAnalyzing ? theme.onPrimary : theme.textMuted
            }
          />
          <Text
            style={[
              styles.analyzeBtnText,
              {
                color:
                  selectedAsset && !isAnalyzing
                    ? theme.onPrimary
                    : theme.textMuted,
              },
            ]}
          >
            {isAnalyzing ? 'Analyzing…' : 'Analyze Dish'}
          </Text>
        </MinimalPressable>

        {/* Transparent Demo Mode Controls */}
        {isDemoMode ? (
          <ScrollSection
            style={[
              styles.demoControls,
              {
                backgroundColor: theme.surface,
                borderColor: theme.border,
              },
            ]}
          >
            <Text style={[styles.demoEyebrow, { color: theme.accentText }]}>
              DEMO PREVIEW OPTIONS
            </Text>
            <Text style={[styles.demoHint, { color: theme.textSecondary }]}>
              Because Demo Mode is active, analyzing any photo previews local fixture data (no real ML prediction or confidence score).
            </Text>

            <View style={styles.chipWrap}>
              {DEMO_SCENARIOS.map((item) => {
                const active = demoScenario === item.key;
                return (
                  <MinimalPressable
                    key={item.key}
                    onPress={() => setDemoScenario(item.key)}
                    style={[
                      styles.chip,
                      {
                        backgroundColor: active
                          ? theme.primary
                          : theme.surfaceMuted,
                        borderColor: active ? theme.primary : theme.border,
                      },
                    ]}
                  >
                    <Text
                      style={[
                        styles.chipText,
                        { color: active ? theme.onPrimary : theme.text },
                      ]}
                    >
                      {item.label}
                    </Text>
                  </MinimalPressable>
                );
              })}
            </View>

            {demoScenario !== 'unknown' ? (
              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={styles.dishChipsRow}
              >
                {INITIAL_FOODS.map((food) => {
                  const selected = demoFoodId === food.food_id;
                  return (
                    <MinimalPressable
                      key={food.food_id}
                      onPress={() => setDemoFoodId(food.food_id)}
                      style={[
                        styles.chip,
                        {
                          backgroundColor: selected
                            ? theme.accentSoft
                            : theme.surfaceMuted,
                          borderColor: selected ? theme.accent : theme.border,
                        },
                      ]}
                    >
                      <Text
                        style={[
                          styles.chipText,
                          {
                            color: selected
                              ? theme.accentText
                              : theme.textSecondary,
                          },
                        ]}
                      >
                        {food.food_name}
                      </Text>
                    </MinimalPressable>
                  );
                })}
              </ScrollView>
            ) : null}
          </ScrollSection>
        ) : null}
      </FadeView>
    </ScrollSurface>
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
    marginBottom: 18,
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
  previewCard: {
    borderRadius: RADII.xl,
    padding: 14,
    borderWidth: 1,
    marginBottom: 14,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 2,
  },
  imageFrame: {
    borderRadius: RADII.lg,
    overflow: 'hidden',
    height: 240,
  },
  previewImage: {
    width: '100%',
    height: '100%',
  },
  processingOverlay: {
    ...StyleSheet.absoluteFillObject,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 20,
    gap: 12,
  },
  processingText: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '600',
    color: '#FAF7F0',
    textAlign: 'center',
  },
  cancelPill: {
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: RADII.pill,
    backgroundColor: 'rgba(250, 247, 240, 0.18)',
    borderWidth: 1,
    borderColor: 'rgba(250, 247, 240, 0.45)',
  },
  cancelPillText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
    color: '#FAF7F0',
  },
  previewActionsRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 12,
  },
  secondaryActionBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 11,
    borderRadius: RADII.md,
    gap: 7,
  },
  secondaryActionText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
  removeBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 14,
    paddingVertical: 11,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 6,
  },
  removeBtnText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '600',
  },
  emptyPreview: {
    borderRadius: RADII.lg,
    paddingVertical: 38,
    paddingHorizontal: 22,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
  },
  emptyIconCircle: {
    width: 60,
    height: 60,
    borderRadius: 30,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 4,
  },
  emptyTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 18,
    fontWeight: '700',
  },
  emptyDesc: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 18,
    textAlign: 'center',
  },
  sourceButtonsRow: {
    flexDirection: 'row',
    gap: 12,
    marginBottom: 14,
  },
  sourceBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 14,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 8,
  },
  sourceBtnText: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '700',
  },
  errorCard: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    padding: 13,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 10,
    marginBottom: 14,
  },
  errorTextCol: {
    flex: 1,
    gap: 6,
  },
  errorMessage: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 18,
  },
  settingsLinkWrap: {
    alignSelf: 'flex-start',
  },
  settingsLink: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
  analyzeBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 15,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 8,
    marginBottom: 18,
  },
  analyzeBtnText: {
    fontFamily: FONT_SANS,
    fontSize: 15,
    fontWeight: '700',
  },
  demoControls: {
    borderRadius: RADII.lg,
    padding: 15,
    borderWidth: 1,
    gap: 10,
  },
  demoEyebrow: {
    fontFamily: FONT_SANS,
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 0.9,
  },
  demoHint: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
  },
  chipWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  dishChipsRow: {
    gap: 8,
    paddingTop: 2,
  },
  chip: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: RADII.pill,
    borderWidth: 1,
  },
  chipText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    fontWeight: '600',
  },
});
