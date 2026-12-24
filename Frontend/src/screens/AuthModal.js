import { ScrollSurface, ScrollInput } from '../components/ScrollSurface';
import React, { useEffect, useRef, useState } from 'react';
import {
  KeyboardAvoidingView,
  Modal,
  Platform,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  RefreshCw,
  User,
  X,
} from 'lucide-react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path } from 'react-native-svg';
import { BotanicalLoader } from '../components/BotanicalLoader';
import { BrandMark, ModeBadge } from '../components/BrandMark';
import { FadeView, MinimalPressable } from '../components/Motion';
import {
  resendLoginOtp,
  signInUser,
  signInWithGoogle,
  signUpUser,
  validateEmail,
  verifyLoginOtp,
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

export function AuthModal({ visible, initialMode = 'signin', apiBaseUrl, onClose, onAuthSuccess }) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const [mode, setMode] = useState(initialMode);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [code, setCode] = useState('');
  const [challenge, setChallenge] = useState(null);
  const [now, setNow] = useState(Date.now());
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [allowExistingLogin, setAllowExistingLogin] = useState(false);
  const busyRef = useRef(false);
  const isSignUp = mode === 'signup';
  const expiresIn = challenge ? Math.max(0, Math.ceil((challenge.expiresAt - now) / 1000)) : 0;
  const cooldown = challenge ? Math.max(0, Math.ceil((challenge.resendAt - now) / 1000)) : 0;

  useEffect(() => {
    if (!visible) return;
    setMode(initialMode === 'signup' ? 'signup' : 'signin');
    setFullName(''); setEmail(''); setPassword(''); setShowPassword(false);
    setCode(''); setChallenge(null); setError(''); setInfo(''); setAllowExistingLogin(false);
  }, [visible, initialMode]);
  useEffect(() => {
    if (!visible || !challenge) return undefined;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [visible, challenge]);

  function backToForm() {
    if (busyRef.current) return;
    setChallenge(null); setCode(''); setPassword(''); setShowPassword(false);
    setError(''); setInfo(''); setAllowExistingLogin(false);
  }
  function close() {
    if (busyRef.current) return;
    backToForm();
    onClose();
  }
  function selectMode(next) {
    if (busyRef.current) return;
    backToForm(); setMode(next);
  }
  async function run(label, action) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(label); setError('');
    try { await action(); }
    catch { setError('Something went wrong. Please try again.'); }
    finally { busyRef.current = false; setBusy(''); }
  }
  function accept(session) {
    setPassword(''); setCode(''); setChallenge(null); setError(''); setInfo('');
    onAuthSuccess(session);
  }
  async function submit(ignorePending = false) {
    if (busyRef.current) return;
    if (challenge) {
      if (Date.now() >= challenge.expiresAt) { setError('Code expired. Start sign-in again.'); return; }
      if (!/^\d{6}$/.test(code)) { setError('Enter the six-digit code.'); return; }
      return run('Verifying code…', async () => {
        const result = await verifyLoginOtp({ challenge, code, password });
        if (!result.ok) { setError(result.error); setCode(''); return; }
        accept(result.session);
      });
    }
    if (!validateEmail(email)) { setError('Enter a valid email address.'); return; }
    if (!password || password.length > 128) { setError('Enter a valid password.'); return; }
    if (isSignUp) {
      if (fullName.trim().length < 2 || fullName.trim().length > 100) {
        setError('Enter your full name (2–100 characters).'); return;
      }
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/[0-9]/.test(password)) {
        setError('Use at least 8 characters, including a letter and a number.'); return;
      }
      return run('Creating registration…', async () => {
        const result = await signUpUser({ fullName, email, password, baseUrl: apiBaseUrl });
        if (!result.ok) { setError(result.error); return; }
        // Registration creates a pending enrollment, not a signed-in user.
        setMode('signin'); setEmail(result.email); setPassword(''); setShowPassword(false);
        setInfo('Registration started. Sign in with your email and password, then verify the code. Your password becomes active after verification.');
        setAllowExistingLogin(false);
      });
    }
    return run('Sending verification code…', async () => {
      const result = await signInUser({ email, password, baseUrl: apiBaseUrl, ignorePending });
      if (!result.ok) {
        setError(result.error);
        setAllowExistingLogin(Boolean(result.hadPending && [401, 409].includes(result.status)));
        return;
      }
      setEmail(result.challenge.email); setChallenge(result.challenge); setNow(Date.now());
      setCode(''); setInfo(result.challenge.message); setAllowExistingLogin(false); setShowPassword(false);
    });
  }
  async function resend() {
    return run('Sending a new code…', async () => {
      const result = await resendLoginOtp({ challenge });
      if (!result.ok) { setError(result.error); return; }
      setChallenge(result.challenge); setNow(Date.now()); setCode(''); setInfo(result.challenge.message);
    });
  }
  async function google() {
    return run('Connecting to Google…', async () => {
      const result = await signInWithGoogle({ baseUrl: apiBaseUrl });
      if (!result.ok) { setError(result.error); return; }
      accept(result.session);
    });
  }

  const inputBox = [styles.inputBox, { backgroundColor: theme.surfaceMuted, borderColor: theme.border }];
  const inputStyle = [styles.input, { color: theme.text }];
  const labelStyle = [styles.fieldLabel, { color: theme.textMuted }];
  return (
    <Modal visible={visible} animationType="fade" onRequestClose={close} statusBarTranslucent>
      <KeyboardAvoidingView style={[styles.root, { backgroundColor: theme.background }]}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View style={[styles.topBar, { paddingTop: Math.max(insets.top, 16) + 4, borderBottomColor: theme.border }]}>
          <ModeBadge isDemo={false} compact />
          <MinimalPressable onPress={close} disabled={!!busy} accessibilityLabel="Close sign in screen"
            style={[styles.closeBtn, { backgroundColor: theme.surfaceSecondary, borderColor: theme.border }]}>
            <X size={18} color={theme.heading} />
          </MinimalPressable>
        </View>
        <ScrollSurface keyboardAware contentContainerStyle={[styles.scrollContent, { paddingBottom: Math.max(insets.bottom, 24) + 16 }]}
          keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false}>
          <FadeView triggerKey={`${mode}-${!!challenge}`}>
            <View style={styles.brandIntro}>
              <BrandMark size={48} />
              <Text style={[styles.title, { color: theme.heading }]}>
                {challenge ? 'Verify your email' : isSignUp ? 'Create your account' : 'Welcome back'}
              </Text>
              <Text style={[styles.subtitle, { color: theme.textSecondary }]}>
                {challenge ? `Enter the six-digit verification code sent to ${challenge.email}.` :
                  isSignUp ? 'Register with your email or continue with Google.' : 'Sign in with your email, password and verification code, or use Google.'}
              </Text>
            </View>
            {!challenge && <>
              <View style={styles.socialCol}>
                <MinimalPressable onPress={google} disabled={!!busy} accessibilityLabel="Continue with Google"
                  style={[styles.socialBtn, { backgroundColor: theme.surface, borderColor: theme.borderStrong, opacity: busy ? 0.6 : 1 }]}>
                  <GoogleLogo size={18} />
                  <Text style={[styles.socialBtnText, { color: theme.headingStrong }]}>Continue with Google</Text>
                </MinimalPressable>
              </View>
              <View style={styles.dividerRow}>
                <View style={[styles.dividerLine, { backgroundColor: theme.border }]} />
                <Text style={[styles.dividerText, { color: theme.textMuted }]}>OR WITH EMAIL</Text>
                <View style={[styles.dividerLine, { backgroundColor: theme.border }]} />
              </View>
              <View style={styles.modeRow}>
                {[{ key: 'signin', label: 'Sign In' }, { key: 'signup', label: 'Sign Up' }].map(tab => (
                  <MinimalPressable key={tab.key} disabled={!!busy} onPress={() => selectMode(tab.key)}
                    style={[styles.modePill, { backgroundColor: mode === tab.key ? theme.accentSoft : theme.surfaceMuted,
                      borderColor: mode === tab.key ? theme.accent : theme.border }]}>
                    <Text style={[styles.modePillText, { color: mode === tab.key ? theme.accentText : theme.textSecondary }]}>{tab.label}</Text>
                  </MinimalPressable>
                ))}
              </View>
            </>}
            <View style={[styles.formCard, { backgroundColor: theme.surface, borderColor: theme.border, shadowColor: theme.shadowColor }]}>
              {!!info && <View style={[styles.infoBox, { backgroundColor: theme.statusSuccessSoft, borderColor: theme.borderStrong }]}>
                <CheckCircle2 size={16} color={theme.statusSuccess} />
                <Text style={[styles.infoText, { color: theme.text }]}>{info}</Text>
              </View>}
              {challenge ? <>
                <View style={styles.fieldGroup}>
                  <Text style={labelStyle}>6-DIGIT OTP CODE</Text>
                  <View style={inputBox}>
                    <KeyRound size={17} color={theme.textMuted} />
                    <ScrollInput value={code} editable={!busy && expiresIn > 0} onChangeText={value => setCode(value.replace(/[^0-9]/g, '').slice(0, 6))}
                      placeholder="••••••" placeholderTextColor={theme.textMuted} keyboardType="number-pad" maxLength={6}
                      textContentType="oneTimeCode" accessibilityLabel="Verification code" style={[styles.otpInput, { color: theme.headingStrong }]} />
                  </View>
                  <Text style={[styles.linkText, { color: theme.textMuted }]}>{expiresIn > 0 ? `Code expires in ${Math.floor(expiresIn / 60)}:${String(expiresIn % 60).padStart(2, '0')}` : 'Code expired. Start sign-in again.'}</Text>
                </View>
                <View style={styles.otpFooterRow}>
                  <MinimalPressable disabled={!!busy} onPress={backToForm}>
                    <Text style={[styles.linkText, { color: theme.textSecondary }]}>Back to sign in</Text>
                  </MinimalPressable>
                  <MinimalPressable disabled={!!busy || cooldown > 0 || expiresIn === 0} onPress={resend} style={styles.resendRow}>
                    <RefreshCw size={13} color={cooldown || !expiresIn ? theme.textMuted : theme.heading} />
                    <Text style={[styles.linkText, { color: cooldown || !expiresIn ? theme.textMuted : theme.heading }]}>
                      {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend OTP'}
                    </Text>
                  </MinimalPressable>
                </View>
              </> : <>
                {isSignUp && <View style={styles.fieldGroup}>
                  <Text style={labelStyle}>FULL NAME</Text>
                  <View style={inputBox}>
                    <User size={17} color={theme.textMuted} />
                    <ScrollInput value={fullName} onChangeText={setFullName} editable={!busy} maxLength={100} placeholder="Asha Naik"
                      placeholderTextColor={theme.textMuted} autoCapitalize="words" style={inputStyle} accessibilityLabel="Full name" />
                  </View>
                </View>}
                <View style={styles.fieldGroup}>
                  <Text style={labelStyle}>EMAIL ADDRESS</Text>
                  <View style={inputBox}>
                    <Mail size={17} color={theme.textMuted} />
                    <ScrollInput value={email} onChangeText={value => { setEmail(value); setAllowExistingLogin(false); }} editable={!busy} maxLength={255}
                      placeholder="you@example.com" placeholderTextColor={theme.textMuted} keyboardType="email-address" autoCapitalize="none" autoCorrect={false}
                      style={inputStyle} accessibilityLabel="Email address" />
                  </View>
                </View>
                <View style={styles.fieldGroup}>
                  <Text style={labelStyle}>PASSWORD{isSignUp ? ' (MIN 8 CHARACTERS)' : ''}</Text>
                  <View style={inputBox}>
                    <Lock size={17} color={theme.textMuted} />
                    <ScrollInput value={password} onChangeText={setPassword} editable={!busy} maxLength={128} placeholder="••••••••"
                      placeholderTextColor={theme.textMuted} secureTextEntry={!showPassword} autoCapitalize="none" autoCorrect={false}
                      textContentType={isSignUp ? 'newPassword' : 'password'} style={inputStyle} accessibilityLabel="Password" />
                    <MinimalPressable onPress={() => setShowPassword(prev => !prev)} disabled={!!busy} hitSlop={8}
                      accessibilityLabel={showPassword ? 'Hide password' : 'Show password'}>
                      {showPassword ? <EyeOff size={17} color={theme.textMuted} /> : <Eye size={17} color={theme.textMuted} />}
                    </MinimalPressable>
                  </View>
                </View>
              </>}
              {!!error && <View style={[styles.errorBox, { backgroundColor: theme.statusErrorSoft, borderColor: theme.statusError }]}>
                <AlertCircle size={16} color={theme.statusError} />
                <Text style={[styles.errorText, { color: theme.text }]}>{error}</Text>
              </View>}
              {busy ? <View style={styles.loaderWrap}><BotanicalLoader size="sm" label={busy} /></View> : <>
                <MinimalPressable onPress={() => submit(false)} disabled={!!challenge && expiresIn === 0}
                  style={[styles.submitBtn, { backgroundColor: theme.primary, opacity: challenge && !expiresIn ? 0.5 : 1 }]}>
                  <Text style={[styles.submitText, { color: theme.onPrimary }]}>
                    {challenge ? 'Verify Code & Sign In' : isSignUp ? 'Create Account' : 'Send Verification Code'}
                  </Text>
                </MinimalPressable>
                {!challenge && !isSignUp && allowExistingLogin && <MinimalPressable onPress={() => submit(true)} style={styles.guestBtn}>
                  <Text style={[styles.linkText, { color: theme.heading }]}>Already activated? Sign in as an existing account</Text>
                </MinimalPressable>}
              </>}
            </View>
            <MinimalPressable onPress={close} disabled={!!busy} style={styles.guestBtn}>
              <Text style={[styles.guestText, { color: theme.textSecondary }]}>Continue without signing in</Text>
            </MinimalPressable>
          </FadeView>
        </ScrollSurface>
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
    marginBottom: 12,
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
  modeRow: {
    flexDirection: 'row',
    gap: 8,
    marginBottom: 12,
  },
  modePill: {
    paddingHorizontal: 14,
    paddingVertical: 7,
    borderRadius: RADII.pill,
    borderWidth: 1,
  },
  modePillText: {
    fontFamily: FONT_SANS,
    fontSize: 12,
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
  otpInput: {
    flex: 1,
    fontFamily: FONT_SANS,
    fontSize: 20,
    fontWeight: '700',
    letterSpacing: 6,
  },
  otpFooterRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: -2,
  },
  resendRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
  },
  linkText: {
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    fontWeight: '600',
  },
  infoBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    padding: 11,
    borderRadius: RADII.md,
    borderWidth: 1,
    gap: 8,
  },
  infoText: {
    flex: 1,
    fontFamily: FONT_SANS,
    fontSize: 12.5,
    lineHeight: 18,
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
