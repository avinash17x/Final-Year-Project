import { ScrollSurface, ScrollSection, ScrollInput } from '../components/ScrollSurface';
import React, { useState } from 'react';
import {
  ActivityIndicator,
  StyleSheet,
  Switch,
  Text,
  View,
} from 'react-native';
import {
  CheckCircle2,
  LogIn,
  LogOut,
  Monitor,
  Moon,
  Server,
  ShieldCheck,
  Sun,
  UserPlus,
} from 'lucide-react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AccountAvatar } from '../components/AccountAvatar';
import { ModeBadge } from '../components/BrandMark';
import { FadeView, MinimalPressable } from '../components/Motion';
import { checkBackendHealth } from '../services/api';
import { PALETTE } from '../theme/colors';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';

const THEME_OPTIONS = [
  { key: 'system', label: 'System', Icon: Monitor },
  { key: 'light', label: 'Light', Icon: Sun },
  { key: 'dark', label: 'Dark', Icon: Moon },
];

export function ProfileScreen({
  isDemoMode,
  apiBaseUrl,
  onSaveApiSettings,
  currentUser,
  isDemoSession,
  syncedToDb,
  onOpenAuth,
  onSignOut,
}) {
  const {
    theme,
    themePreference,
    setThemePreference,
    userReduceMotion,
    setUserReduceMotion,
  } = useTheme();
  const insets = useSafeAreaInsets();

  const [draftUrl, setDraftUrl] = useState(apiBaseUrl);
  const [testing, setTesting] = useState(false);
  const [healthStatus, setHealthStatus] = useState(null);

  const handleToggleDemoMode = (nextIsDemo) => {
    setHealthStatus(null);
    onSaveApiSettings({
      useDemoMode: nextIsDemo,
      baseUrl: draftUrl,
    });
  };

  const handleApplyUrl = () => {
    setHealthStatus(null);
    onSaveApiSettings({
      useDemoMode: isDemoMode,
      baseUrl: draftUrl,
    });
  };

  const handleTestConnection = async () => {
    setTesting(true);
    setHealthStatus(null);
    const clean = await onSaveApiSettings({
      useDemoMode: isDemoMode,
      baseUrl: draftUrl,
    });
    const res = await checkBackendHealth(clean.baseUrl);
    setHealthStatus(res);
    setTesting(false);
  };

  return (
    <ScrollSurface keyboardAware automaticallyAdjustKeyboardInsets
      style={[styles.container, { backgroundColor: theme.background }]}
      contentContainerStyle={[
        styles.content,
        { paddingTop: Math.max(insets.top, 16) + 8 },
      ]}
      showsVerticalScrollIndicator={false}
    >
      <FadeView triggerKey="profile">
        <ScrollSection hero style={styles.header}>
          <View style={styles.headerTopRow}>
            <ModeBadge isDemo={isDemoMode} />
            <AccountAvatar user={currentUser} size={38} />
          </View>
          <Text style={[styles.title, { color: theme.heading }]}>
            Profile & Preferences
          </Text>
          <Text style={[styles.subtitle, { color: theme.textSecondary }]}>
            Manage your account, appearance, motion, and backend connectivity.
          </Text>
        </ScrollSection>

        {/* Account Card */}
        <ScrollSection
          style={[
            styles.card,
            {
              backgroundColor: theme.surface,
              borderColor: theme.border,
              shadowColor: theme.shadowColor,
            },
          ]}
        >
          <Text style={[styles.cardEyebrow, { color: theme.textMuted }]}>
            ACCOUNT
          </Text>
          {currentUser ? (
            <>
              <View style={styles.accountRow}>
                <AccountAvatar user={currentUser} size={54} />
                <View style={styles.accountInfo}>
                  <Text
                    style={[styles.cardTitle, { color: theme.headingStrong }]}
                    numberOfLines={1}
                  >
                    {currentUser.full_name}
                  </Text>
                  <Text
                    style={[styles.accountEmail, { color: theme.textSecondary }]}
                    numberOfLines={1}
                  >
                    {currentUser.email}
                  </Text>
                  <Text
                    style={[
                      styles.accountModeTag,
                      {
                        color: isDemoSession
                          ? theme.accentText
                          : theme.statusSuccess,
                      },
                    ]}
                  >
                    {isDemoSession
                      ? `Local Demo Account${currentUser.email_verified ? ' · Email Verified' : ''}`
                      : currentUser.auth_provider === 'clerk'
                        ? `Clerk (${currentUser.oauth_provider || 'email'})${currentUser.email_verified ? ' · Email Verified' : ''}${syncedToDb ? ' · Saved in DB' : ''}`
                        : `Verified Backend Session${currentUser.email_verified ? ' · Email Verified' : ''}`}
                  </Text>
                </View>
              </View>

              <MinimalPressable
                onPress={onSignOut}
                style={[
                  styles.signOutBtn,
                  {
                    backgroundColor: theme.surfaceSecondary,
                    borderColor: theme.borderStrong,
                  },
                ]}
              >
                <LogOut size={16} color={theme.heading} />
                <Text style={[styles.signOutText, { color: theme.heading }]}>
                  Sign Out
                </Text>
              </MinimalPressable>
            </>
          ) : (
            <>
              <Text style={[styles.cardTitle, { color: theme.headingStrong }]}>
                Sign in or create an account
              </Text>
              <Text style={[styles.cardDesc, { color: theme.textSecondary }]}>
                Sign in to personalize NutriGoa across sessions, or continue browsing as a guest anytime.
              </Text>
              <View style={styles.authButtonsRow}>
                <MinimalPressable
                  onPress={() => onOpenAuth('signin')}
                  style={[
                    styles.authPrimaryBtn,
                    { backgroundColor: theme.primary },
                  ]}
                >
                  <LogIn size={16} color={theme.onPrimary} />
                  <Text
                    style={[styles.authPrimaryText, { color: theme.onPrimary }]}
                  >
                    Sign In
                  </Text>
                </MinimalPressable>
                <MinimalPressable
                  onPress={() => onOpenAuth('signup')}
                  style={[
                    styles.authSecondaryBtn,
                    {
                      backgroundColor: theme.surfaceSecondary,
                      borderColor: theme.borderStrong,
                    },
                  ]}
                >
                  <UserPlus size={16} color={theme.heading} />
                  <Text
                    style={[styles.authSecondaryText, { color: theme.heading }]}
                  >
                    Sign Up
                  </Text>
                </MinimalPressable>
              </View>
            </>
          )}
        </ScrollSection>

        {/* Appearance Card */}
        <ScrollSection
          style={[
            styles.card,
            {
              backgroundColor: theme.surface,
              borderColor: theme.border,
              shadowColor: theme.shadowColor,
            },
          ]}
        >
          <Text style={[styles.cardEyebrow, { color: theme.textMuted }]}>
            APPEARANCE
          </Text>
          <Text style={[styles.cardTitle, { color: theme.headingStrong }]}>
            Theme Mode
          </Text>
          <Text style={[styles.cardDesc, { color: theme.textSecondary }]}>
            Switch seamlessly between Sage light mode, Graphite dark mode, or your device default.
          </Text>

          <View style={styles.themeRow}>
            {THEME_OPTIONS.map(({ key, label, Icon }) => {
              const active = themePreference === key;
              return (
                <MinimalPressable
                  key={key}
                  onPress={() => setThemePreference(key)}
                  style={[
                    styles.themeChoice,
                    {
                      backgroundColor: active
                        ? theme.primary
                        : theme.surfaceSecondary,
                      borderColor: active ? theme.primary : theme.border,
                    },
                  ]}
                >
                  <Icon
                    size={16}
                    color={active ? theme.onPrimary : theme.heading}
                  />
                  <Text
                    style={[
                      styles.themeChoiceText,
                      { color: active ? theme.onPrimary : theme.heading },
                    ]}
                  >
                    {label}
                  </Text>
                </MinimalPressable>
              );
            })}
          </View>

          <View style={[styles.divider, { backgroundColor: theme.border }]} />

          <View style={styles.switchRow}>
            <View style={styles.switchLabelCol}>
              <Text
                style={[styles.switchTitle, { color: theme.headingStrong }]}
              >
                Minimal Animations (Reduce Motion)
              </Text>
              <Text style={[styles.switchSub, { color: theme.textSecondary }]}>
                Disables even subtle fades and tap transitions.
              </Text>
            </View>
            <Switch
              value={userReduceMotion}
              onValueChange={setUserReduceMotion}
              trackColor={{
                false: theme.barTrack,
                true: theme.primary,
              }}
              thumbColor={theme.warmCream}
            />
          </View>

          {/* Brand Palette Swatches */}
          <View style={styles.swatchRow}>
            {[
              PALETTE.deepLeafyGreen,
              PALETTE.softSage,
              PALETTE.warmCream,
              PALETTE.mutedCoral,
              PALETTE.charcoal,
            ].map((hex) => (
              <View
                key={hex}
                style={[
                  styles.swatch,
                  { backgroundColor: hex, borderColor: theme.borderStrong },
                ]}
              />
            ))}
          </View>
        </ScrollSection>

        {/* Backend Integration Card */}
        <ScrollSection
          style={[
            styles.card,
            {
              backgroundColor: theme.surface,
              borderColor: theme.border,
              shadowColor: theme.shadowColor,
            },
          ]}
        >
          <View style={styles.cardTitleRow}>
            <Server size={17} color={theme.heading} />
            <Text style={[styles.cardTitle, { color: theme.headingStrong }]}>
              Data Source
            </Text>
          </View>

          <View style={styles.switchRow}>
            <View style={styles.switchLabelCol}>
              <Text
                style={[styles.switchTitle, { color: theme.headingStrong }]}
              >
                Use Demo Preview Mode
              </Text>
              <Text style={[styles.switchSub, { color: theme.textSecondary }]}>
                Uses local illustrative data instead of calling the FastAPI backend.
              </Text>
            </View>
            <Switch
              value={isDemoMode}
              onValueChange={handleToggleDemoMode}
              trackColor={{
                false: theme.barTrack,
                true: theme.accent,
              }}
              thumbColor={theme.warmCream}
            />
          </View>

          <Text style={[styles.inputLabel, { color: theme.textMuted }]}>
            FASTAPI BASE URL (LAN IP FOR DEVICE TESTING)
          </Text>
          <ScrollInput
            value={draftUrl}
            onChangeText={setDraftUrl}
            onBlur={handleApplyUrl}
            autoCapitalize="none"
            autoCorrect={false}
            placeholder="http://192.168.1.100:8000"
            placeholderTextColor={theme.textMuted}
            style={[
              styles.urlInput,
              {
                backgroundColor: theme.surfaceMuted,
                borderColor: theme.border,
                color: theme.text,
              },
            ]}
          />

          <MinimalPressable
            onPress={handleTestConnection}
            disabled={testing}
            style={[
              styles.testBtn,
              {
                backgroundColor: theme.surfaceSecondary,
                borderColor: theme.borderStrong,
              },
            ]}
          >
            {testing ? (
              <ActivityIndicator size="small" color={theme.heading} />
            ) : (
              <Text style={[styles.testBtnText, { color: theme.heading }]}>
                Test Backend Health (GET /)
              </Text>
            )}
          </MinimalPressable>

          {healthStatus ? (
            <View
              style={[
                styles.healthBox,
                {
                  backgroundColor: healthStatus.ok
                    ? theme.statusSuccessSoft
                    : theme.statusErrorSoft,
                  borderColor: healthStatus.ok
                    ? theme.statusSuccess
                    : theme.statusError,
                },
              ]}
            >
              <Text
                style={[
                  styles.healthText,
                  {
                    color: healthStatus.ok
                      ? theme.statusSuccess
                      : theme.statusError,
                  },
                ]}
              >
                {healthStatus.message}
              </Text>
            </View>
          ) : null}
        </ScrollSection>

        {/* Purpose, Per-100g & Privacy */}
        <ScrollSection
          style={[
            styles.card,
            {
              backgroundColor: theme.surface,
              borderColor: theme.border,
              shadowColor: theme.shadowColor,
            },
          ]}
        >
          <View style={styles.cardTitleRow}>
            <CheckCircle2 size={17} color={theme.heading} />
            <Text style={[styles.cardTitle, { color: theme.headingStrong }]}>
              Why Per 100 Grams?
            </Text>
          </View>
          <Text style={[styles.cardDesc, { color: theme.textSecondary }]}>
            NutriGoa standardizes calories, protein, carbohydrates, fat, and fibre per 100 g edible portion so dishes are directly comparable without guessing plate size or portion weights.
          </Text>

          <View style={[styles.divider, { backgroundColor: theme.border }]} />

          <View style={styles.cardTitleRow}>
            <ShieldCheck size={17} color={theme.heading} />
            <Text style={[styles.cardTitle, { color: theme.headingStrong }]}>
              Privacy & Scope
            </Text>
          </View>
          <Text style={[styles.cardDesc, { color: theme.textSecondary }]}>
            Scan history and permanent photo storage remain disabled in this version. NutriGoa is an informational food guide covering 8 initial dishes, not medical or dietary advice.
          </Text>
        </ScrollSection>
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
  card: {
    borderRadius: RADII.xl,
    padding: 18,
    borderWidth: 1,
    gap: 10,
    marginBottom: 14,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.05,
    shadowRadius: 10,
    elevation: 1,
  },
  cardEyebrow: {
    fontFamily: FONT_SANS,
    fontSize: 10.5,
    fontWeight: '700',
    letterSpacing: 1.0,
  },
  cardTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  cardTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 18,
    fontWeight: '700',
  },
  cardDesc: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    lineHeight: 19,
  },
  themeRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 4,
  },
  themeChoice: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 11,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 6,
  },
  themeChoiceText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
  divider: {
    height: 1,
    marginVertical: 4,
  },
  switchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 12,
  },
  switchLabelCol: {
    flex: 1,
    gap: 2,
  },
  switchTitle: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '700',
  },
  switchSub: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
  },
  swatchRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 4,
  },
  swatch: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 1,
  },
  inputLabel: {
    fontFamily: FONT_SANS,
    fontSize: 10.5,
    fontWeight: '700',
    letterSpacing: 0.8,
    marginTop: 4,
  },
  urlInput: {
    borderWidth: 1,
    borderRadius: RADII.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontFamily: FONT_SANS,
    fontSize: 13.5,
  },
  testBtn: {
    paddingVertical: 12,
    borderRadius: RADII.md,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 44,
  },
  testBtnText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
  healthBox: {
    padding: 11,
    borderRadius: RADII.md,
    borderWidth: 1,
  },
  healthText: {
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    fontWeight: '600',
  },
  accountRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  profileAvatar: {
    width: 50,
    height: 50,
    borderRadius: 25,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  profileAvatarText: {
    fontFamily: FONT_SERIF,
    fontSize: 20,
    fontWeight: '700',
  },
  accountInfo: {
    flex: 1,
    gap: 2,
  },
  accountEmail: {
    fontFamily: FONT_SANS,
    fontSize: 13,
  },
  accountModeTag: {
    fontFamily: FONT_SANS,
    fontSize: 11.5,
    fontWeight: '700',
    marginTop: 2,
  },
  signOutBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 12,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 7,
    marginTop: 4,
  },
  signOutText: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    fontWeight: '700',
  },
  authButtonsRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 4,
  },
  authPrimaryBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 13,
    borderRadius: RADII.md,
    gap: 7,
  },
  authPrimaryText: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '700',
  },
  authSecondaryBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 13,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 7,
  },
  authSecondaryText: {
    fontFamily: FONT_SANS,
    fontSize: 14,
    fontWeight: '700',
  },
});
