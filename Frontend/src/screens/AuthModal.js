import React, { useEffect, useState } from 'react';
import {
  KeyboardAvoidingView,
  Modal,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import {
  AlertCircle,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  User,
  X,
} from 'lucide-react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path } from 'react-native-svg';
import { BotanicalLoader } from '../components/BotanicalLoader';
import { BrandMark, ModeBadge } from '../components/BrandMark';
import { useClerkAuthBridge } from '../components/ClerkAuthContext';
import { FadeView, MinimalPressable } from '../components/Motion';
import {
  signInUser,
  signInWithDemoOAuth,
  signUpUser,
  validateEmail,
} from '../services/auth';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';

function GoogleLogo({ size = 18 }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path
        d="M21.8 12.2c0-.7-.1-1.4-.2-2H12v3.8h5.5c-.2 1.2-.9 2.3-2 3v2.5h3.2c1.9-1.7 3.1-4.3 3.1-7.3Z"
        fill="#4285F4"
      />
      <Path
        d="M12 22c2.7 0 5-.9 6.7-2.5l-3.2-2.5c-.9.6-2.1 1-3.5 1-2.7 0-4.9-1.8-5.7-4.2H3v2.6C4.7 19.8 8.1 22 12 22Z"
        fill="#34A853"
      />
      <Path
        d="M6.3 13.8c-.2-.6-.3-1.2-.3-1.8s.1-1.2.3-1.8V7.6H3C2.4 9 2 10.4 2 12s.4 3 1 4.4l3.3-2.6Z"
        fill="#FBBC05"
      />
      <Path
        d="M12 6c1.5 0 2.8.5 3.9 1.5l2.9-2.9C17 3 14.7 2 12 2 8.1 2 4.7 4.2 3 7.6l3.3 2.6C7.1 7.8 9.3 6 12 6Z"
        fill="#EA4335"
      />
    </Svg>
  );
}

function GitHubLogo({ size = 18, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path
        fill={color}
        d="M12 2C6.48 2 2 6.59 2 12.25c0 4.53 2.87 8.37 6.84 9.73.5.1.68-.22.68-.49 0-.24-.01-.88-.01-1.73-2.78.62-3.37-1.38-3.37-1.38-.45-1.18-1.11-1.5-1.11-1.5-.91-.64.07-.63.07-.63 1 .07 1.53 1.06 1.53 1.06.89 1.57 2.34 1.12 2.91.86.09-.66.35-1.12.63-1.38-2.22-.26-4.56-1.14-4.56-5.08 0-1.12.39-2.04 1.03-2.76-.1-.26-.45-1.3.1-2.72 0 0 .84-.27 2.75 1.05A9.3 9.3 0 0 1 12 6.84c.85 0 1.71.12 2.51.34 1.91-1.32 2.75-1.05 2.75-1.05.55 1.42.2 2.46.1 2.72.64.72 1.03 1.64 1.03 2.76 0 3.95-2.34 4.82-4.57 5.07.36.32.68.94.68 1.9 0 1.37-.01 2.48-.01 2.82 0 .27.18.59.69.49A10.26 10.26 0 0 0 22 12.25C22 6.59 17.52 2 12 2Z"
      />
    </Svg>
  );
}

export function AuthModal({
  visible,
  initialMode = 'signin', // 'signin' | 'signup'
  isDemoMode,
  apiBaseUrl,
  onClose,
  onAuthSuccess,
}) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const {
    clerkConfigured,
    signInWithOAuth,
    signInWithEmail,
    signUpWithEmail,
    verifyEmailCode,
  } = useClerkAuthBridge();

  const [mode, setMode] = useState(initialMode);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [verificationCode, setVerificationCode] = useState('');
  const [pendingVerification, setPendingVerification] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submittingLabel, setSubmittingLabel] = useState('Signing in…');
  const [errorMsg, setErrorMsg] = useState(null);

  useEffect(() => {
    if (visible) {
      setMode(initialMode);
      setErrorMsg(null);
      setSubmitting(false);
      setPendingVerification(false);
      setVerificationCode('');
    }
  }, [visible, initialMode]);

  const isSignUp = mode === 'signup';

  const handleSocialPress = async (strategy) => {
    if (submitting) return;
    const providerName = strategy === 'oauth_github' ? 'GitHub' : 'Google';
    setErrorMsg(null);
    setSubmitting(true);
    setSubmittingLabel(`Continuing with ${providerName}…`);

    if (clerkConfigured) {
      const res = await signInWithOAuth(strategy);
      setSubmitting(false);
      if (!res.ok) {
        setErrorMsg(res.error);
        return;
      }
      onClose();
      return;
    }

    if (isDemoMode) {
      const outcome = await signInWithDemoOAuth(strategy);
      setSubmitting(false);
      if (outcome.ok) {
        onAuthSuccess(outcome.session);
      }
      return;
    }

    setSubmitting(false);
    setErrorMsg(
      `Add EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY in Frontend/.env to enable live ${providerName} sign-in via Clerk.`
    );
  };

  const handleSubmitEmail = async () => {
    if (submitting) return;
    setErrorMsg(null);

    if (pendingVerification) {
      if (!verificationCode.trim()) {
        setErrorMsg('Enter the verification code sent to your email.');
        return;
      }
      setSubmitting(true);
      setSubmittingLabel('Verifying email…');
      const verifyRes = await verifyEmailCode(verificationCode);
      setSubmitting(false);
      if (!verifyRes.ok) {
        setErrorMsg(verifyRes.error);
        return;
      }
      setPassword('');
      setPendingVerification(false);
      onClose();
      return;
    }

    if (isSignUp && fullName.trim().length < 2) {
      setErrorMsg('Please enter your full name (at least 2 characters).');
      return;
    }
    if (!validateEmail(email)) {
      setErrorMsg('Please enter a valid email address.');
      return;
    }
    if (!password || (isSignUp && password.length < 8)) {
      setErrorMsg(
        isSignUp
          ? 'Password must be at least 8 characters long.'
          : 'Please enter your password.'
      );
      return;
    }

    setSubmitting(true);
    setSubmittingLabel(isSignUp ? 'Creating account…' : 'Signing in…');

    if (clerkConfigured) {
      if (isSignUp) {
        const res = await signUpWithEmail({ fullName, email, password });
        setSubmitting(false);
        if (!res.ok) {
          setErrorMsg(res.error);
          return;
        }
        if (res.needsVerification) {
          setPendingVerification(true);
          return;
        }
        setPassword('');
        onClose();
        return;
      }

      const res = await signInWithEmail(email, password);
      setSubmitting(false);
      if (!res.ok) {
        setErrorMsg(res.error);
        return;
      }
      setPassword('');
      onClose();
      return;
    }

    const outcome = isSignUp
      ? await signUpUser({
          fullName,
          email,
          password,
          useDemoMode: isDemoMode,
          baseUrl: apiBaseUrl,
        })
      : await signInUser({
          email,
          password,
          useDemoMode: isDemoMode,
          baseUrl: apiBaseUrl,
        });

    setSubmitting(false);

    if (!outcome.ok) {
      setErrorMsg(outcome.error);
      return;
    }

    setPassword('');
    onAuthSuccess(outcome.session);
  };

  return (
    <Modal
      visible={visible}
      animationType="fade"
      onRequestClose={onClose}
      statusBarTranslucent
    >
      <KeyboardAvoidingView
        style={[styles.root, { backgroundColor: theme.background }]}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <View
          style={[
            styles.topBar,
            {
              paddingTop: Math.max(insets.top, 16) + 4,
              borderBottomColor: theme.border,
            },
          ]}
        >
          <ModeBadge isDemo={!clerkConfigured && isDemoMode} compact />
          <MinimalPressable
            onPress={onClose}
            accessibilityLabel="Close sign in screen"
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
            { paddingBottom: Math.max(insets.bottom, 24) + 16 },
          ]}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          <FadeView triggerKey={`${mode}-${pendingVerification}`}>
            <View style={styles.brandIntro}>
              <BrandMark size={48} />
              <Text style={[styles.title, { color: theme.heading }]}>
                {pendingVerification
                  ? 'Check your email'
                  : isSignUp
                    ? 'Create your account'
                    : 'Welcome back'}
              </Text>
              <Text style={[styles.subtitle, { color: theme.textSecondary }]}>
                {pendingVerification
                  ? `Enter the verification code sent to ${email.trim().toLowerCase()}.`
                  : isSignUp
                    ? 'Sign up with Google, GitHub, or email to personalize NutriGoa.'
                    : 'Sign in with Google, GitHub, or your NutriGoa email.'}
              </Text>
            </View>

            {!pendingVerification ? (
              <>
                {/* Social Sign In Buttons (Clerk OAuth) */}
                <View style={styles.socialCol}>
                  <MinimalPressable
                    onPress={() => handleSocialPress('oauth_google')}
                    disabled={submitting}
                    accessibilityLabel="Continue with Google"
                    style={[
                      styles.socialBtn,
                      {
                        backgroundColor: theme.surface,
                        borderColor: theme.borderStrong,
                        opacity: submitting ? 0.6 : 1,
                      },
                    ]}
                  >
                    <GoogleLogo size={18} />
                    <Text
                      style={[styles.socialBtnText, { color: theme.headingStrong }]}
                    >
                      Continue with Google
                    </Text>
                  </MinimalPressable>

                  <MinimalPressable
                    onPress={() => handleSocialPress('oauth_github')}
                    disabled={submitting}
                    accessibilityLabel="Continue with GitHub"
                    style={[
                      styles.socialBtn,
                      {
                        backgroundColor: theme.surface,
                        borderColor: theme.borderStrong,
                        opacity: submitting ? 0.6 : 1,
                      },
                    ]}
                  >
                    <GitHubLogo size={18} color={theme.headingStrong} />
                    <Text
                      style={[styles.socialBtnText, { color: theme.headingStrong }]}
                    >
                      Continue with GitHub
                    </Text>
                  </MinimalPressable>
                </View>

                {/* Divider */}
                <View style={styles.dividerRow}>
                  <View
                    style={[styles.dividerLine, { backgroundColor: theme.border }]}
                  />
                  <Text style={[styles.dividerText, { color: theme.textMuted }]}>
                    OR WITH EMAIL
                  </Text>
                  <View
                    style={[styles.dividerLine, { backgroundColor: theme.border }]}
                  />
                </View>

                {/* Sign In / Sign Up Switcher */}
                <View
                  style={[
                    styles.segmentedWrap,
                    {
                      backgroundColor: theme.surfaceSecondary,
                      borderColor: theme.border,
                    },
                  ]}
                >
                  {[
                    { key: 'signin', label: 'Sign In' },
                    { key: 'signup', label: 'Sign Up' },
                  ].map((tab) => {
                    const active = mode === tab.key;
                    return (
                      <MinimalPressable
                        key={tab.key}
                        onPress={() => {
                          setMode(tab.key);
                          setErrorMsg(null);
                        }}
                        style={[
                          styles.segmentBtn,
                          active && { backgroundColor: theme.primary },
                        ]}
                      >
                        <Text
                          style={[
                            styles.segmentText,
                            { color: active ? theme.onPrimary : theme.heading },
                          ]}
                        >
                          {tab.label}
                        </Text>
                      </MinimalPressable>
                    );
                  })}
                </View>
              </>
            ) : null}

            {/* Form Card */}
            <View
              style={[
                styles.formCard,
                {
                  backgroundColor: theme.surface,
                  borderColor: theme.border,
                  shadowColor: theme.shadowColor,
                },
              ]}
            >
              {pendingVerification ? (
                <View style={styles.fieldGroup}>
                  <Text style={[styles.fieldLabel, { color: theme.textMuted }]}>
                    VERIFICATION CODE
                  </Text>
                  <View
                    style={[
                      styles.inputBox,
                      {
                        backgroundColor: theme.surfaceMuted,
                        borderColor: theme.border,
                      },
                    ]}
                  >
                    <KeyRound size={17} color={theme.textMuted} />
                    <TextInput
                      value={verificationCode}
                      onChangeText={setVerificationCode}
                      placeholder="123456"
                      placeholderTextColor={theme.textMuted}
                      keyboardType="number-pad"
                      style={[styles.input, { color: theme.text }]}
                    />
                  </View>
                </View>
              ) : (
                <>
                  {isSignUp ? (
                    <View style={styles.fieldGroup}>
                      <Text
                        style={[styles.fieldLabel, { color: theme.textMuted }]}
                      >
                        FULL NAME
                      </Text>
                      <View
                        style={[
                          styles.inputBox,
                          {
                            backgroundColor: theme.surfaceMuted,
                            borderColor: theme.border,
                          },
                        ]}
                      >
                        <User size={17} color={theme.textMuted} />
                        <TextInput
                          value={fullName}
                          onChangeText={setFullName}
                          placeholder="Asha Naik"
                          placeholderTextColor={theme.textMuted}
                          autoCapitalize="words"
                          style={[styles.input, { color: theme.text }]}
                        />
                      </View>
                    </View>
                  ) : null}

                  <View style={styles.fieldGroup}>
                    <Text style={[styles.fieldLabel, { color: theme.textMuted }]}>
                      EMAIL ADDRESS
                    </Text>
                    <View
                      style={[
                        styles.inputBox,
                        {
                          backgroundColor: theme.surfaceMuted,
                          borderColor: theme.border,
                        },
                      ]}
                    >
                      <Mail size={17} color={theme.textMuted} />
                      <TextInput
                        value={email}
                        onChangeText={setEmail}
                        placeholder="you@example.com"
                        placeholderTextColor={theme.textMuted}
                        keyboardType="email-address"
                        autoCapitalize="none"
                        autoCorrect={false}
                        style={[styles.input, { color: theme.text }]}
                      />
                    </View>
                  </View>

                  <View style={styles.fieldGroup}>
                    <Text style={[styles.fieldLabel, { color: theme.textMuted }]}>
                      PASSWORD {isSignUp ? '(MIN 8 CHARACTERS)' : ''}
                    </Text>
                    <View
                      style={[
                        styles.inputBox,
                        {
                          backgroundColor: theme.surfaceMuted,
                          borderColor: theme.border,
                        },
                      ]}
                    >
                      <Lock size={17} color={theme.textMuted} />
                      <TextInput
                        value={password}
                        onChangeText={setPassword}
                        placeholder="••••••••"
                        placeholderTextColor={theme.textMuted}
                        secureTextEntry={!showPassword}
                        autoCapitalize="none"
                        style={[styles.input, { color: theme.text }]}
                      />
                      <MinimalPressable
                        onPress={() => setShowPassword((prev) => !prev)}
                        hitSlop={8}
                        accessibilityLabel={
                          showPassword ? 'Hide password' : 'Show password'
                        }
                      >
                        {showPassword ? (
                          <EyeOff size={17} color={theme.textMuted} />
                        ) : (
                          <Eye size={17} color={theme.textMuted} />
                        )}
                      </MinimalPressable>
                    </View>
                  </View>
                </>
              )}

              {errorMsg ? (
                <View
                  style={[
                    styles.errorBox,
                    {
                      backgroundColor: theme.statusErrorSoft,
                      borderColor: theme.statusError,
                    },
                  ]}
                >
                  <AlertCircle size={16} color={theme.statusError} />
                  <Text style={[styles.errorText, { color: theme.text }]}>
                    {errorMsg}
                  </Text>
                </View>
              ) : null}

              {submitting ? (
                <View style={styles.loaderWrap}>
                  <BotanicalLoader size="sm" label={submittingLabel} />
                </View>
              ) : (
                <MinimalPressable
                  onPress={handleSubmitEmail}
                  style={[
                    styles.submitBtn,
                    { backgroundColor: theme.primary },
                  ]}
                >
                  <Text
                    style={[styles.submitText, { color: theme.onPrimary }]}
                  >
                    {pendingVerification
                      ? 'Verify Email'
                      : isSignUp
                        ? 'Create Account'
                        : 'Sign In'}
                  </Text>
                </MinimalPressable>
              )}
            </View>

            {!clerkConfigured ? (
              <View
                style={[
                  styles.demoNote,
                  {
                    backgroundColor: theme.accentSoft,
                    borderColor: theme.accent,
                  },
                ]}
              >
                <Text style={[styles.demoNoteText, { color: theme.accentText }]}>
                  Clerk key not set: add EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY in Frontend/.env for live Google & GitHub OAuth. Demo Mode previews social sign-in locally.
                </Text>
              </View>
            ) : null}

            <MinimalPressable onPress={onClose} style={styles.guestBtn}>
              <Text style={[styles.guestText, { color: theme.textSecondary }]}>
                Continue without signing in
              </Text>
            </MinimalPressable>
          </FadeView>
        </ScrollView>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  root: {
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
    gap: 14,
  },
  brandIntro: {
    alignItems: 'center',
    gap: 8,
    marginTop: 4,
    marginBottom: 16,
  },
  title: {
    fontFamily: FONT_SERIF,
    fontSize: 26,
    fontWeight: '700',
    marginTop: 4,
    textAlign: 'center',
  },
  subtitle: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    lineHeight: 19,
    textAlign: 'center',
    paddingHorizontal: 10,
  },
  socialCol: {
    gap: 10,
    marginBottom: 14,
  },
  socialBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 13,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 10,
  },
  socialBtnText: {
    fontFamily: FONT_SANS,
    fontSize: 14.5,
    fontWeight: '700',
  },
  dividerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: 14,
  },
  dividerLine: {
    flex: 1,
    height: 1,
  },
  dividerText: {
    fontFamily: FONT_SANS,
    fontSize: 10.5,
    fontWeight: '700',
    letterSpacing: 1.0,
  },
  segmentedWrap: {
    flexDirection: 'row',
    padding: 4,
    borderRadius: RADII.md,
    borderWidth: 1,
    marginBottom: 14,
  },
  segmentBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: RADII.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  segmentText: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    fontWeight: '700',
  },
  formCard: {
    borderRadius: RADII.xl,
    padding: 18,
    borderWidth: 1,
    gap: 14,
    marginBottom: 12,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 2,
  },
  fieldGroup: {
    gap: 6,
  },
  fieldLabel: {
    fontFamily: FONT_SANS,
    fontSize: 10.5,
    fontWeight: '700',
    letterSpacing: 0.9,
  },
  inputBox: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: RADII.md,
    borderWidth: 1,
    paddingHorizontal: 12,
    height: 48,
    gap: 10,
  },
  input: {
    flex: 1,
    fontFamily: FONT_SANS,
    fontSize: 14.5,
  },
  errorBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    padding: 11,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 8,
  },
  errorText: {
    flex: 1,
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    lineHeight: 18,
  },
  loaderWrap: {
    paddingVertical: 8,
    alignItems: 'center',
  },
  submitBtn: {
    paddingVertical: 15,
    borderRadius: RADII.md,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 2,
  },
  submitText: {
    fontFamily: FONT_SANS,
    fontSize: 15,
    fontWeight: '700',
  },
  demoNote: {
    padding: 12,
    borderRadius: RADII.md,
    borderWidth: 1,
    marginBottom: 6,
  },
  demoNoteText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
    lineHeight: 17,
    textAlign: 'center',
  },
  guestBtn: {
    alignItems: 'center',
    paddingVertical: 10,
  },
  guestText: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    fontWeight: '600',
  },
});
