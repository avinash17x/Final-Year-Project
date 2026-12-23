import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import * as WebBrowser from 'expo-web-browser';
import * as Linking from 'expo-linking';
import Constants from 'expo-constants';
import { Platform } from 'react-native';
import { DEFAULT_API_BASE_URL } from './api';

// The backend, not the mobile client, issues and authorizes all sessions.
const SESSION_KEY = '@nutrigoa/auth_session_v2';
const ACCESS_KEY = 'nutrigoa_access_token_v2';
const REFRESH_KEY = 'nutrigoa_refresh_token_v2';
const REGISTRATION_KEY = 'nutrigoa_pending_registration_v2';
const REDIRECT = 'nutrigoa://auth/callback';
const TIMEOUT_MS = 180000;
let sessionQueue = Promise.resolve();
let oauthBusy = false;

// Serialize storage changes and refresh-token rotation.
function serialized(fn) {
  const result = sessionQueue.then(fn, fn);
  sessionQueue = result.catch(() => {});
  return result;
}
export function normalizeBaseUrl(baseUrl) {
  return (baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, '');
}
const normalizeEmail = email => (email || '').trim().toLowerCase();
export const validateEmail = email => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizeEmail(email));
const failure = (error, status) => ({ ok: false, error, status });

async function request(baseUrl, path, body, token, method = 'POST') {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(`${normalizeBaseUrl(baseUrl)}/api/auth${path}`, {
      method,
      headers: {
        Accept: 'application/json',
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
      signal: controller.signal,
    });
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      const message = typeof data?.detail === 'string' ? data.detail :
        res.status === 422 ? 'Check the information entered and try again.' :
        `Authentication request failed (HTTP ${res.status}).`;
      return failure(message, res.status);
    }
    return { ok: true, data };
  } catch (error) {
    return failure(error?.name === 'AbortError'
      ? 'The request timed out. Check your email or restart sign-in before retrying.'
      : 'Could not reach NutriGoa backend. Check your network and API address.');
  } finally {
    clearTimeout(timeout);
  }
}

function createSession(data, baseUrl) {
  if (data?.user?.auth_provider !== 'supabase' || !data.user.user_id ||
      !data.access_token || !data.refresh_token) {
    throw new Error('Incomplete session returned by backend.');
  }
  const seconds = Number(data.expires_in);
  return {
    user: data.user,
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
    expiresAt: Date.now() + (Number.isFinite(seconds) && seconds > 0 ? seconds * 1000 : 0),
    baseUrl: normalizeBaseUrl(baseUrl),
    isDemo: false,
    syncedToDb: true,
  };
}

async function clearUnlocked() {
  await Promise.all([
    AsyncStorage.removeItem(SESSION_KEY),
    SecureStore.deleteItemAsync(ACCESS_KEY),
    SecureStore.deleteItemAsync(REFRESH_KEY),
  ]);
}
async function loadUnlocked() {
  const raw = await AsyncStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  let profile;
  try { profile = JSON.parse(raw); } catch { await clearUnlocked(); return null; }
  const [accessToken, refreshToken] = await Promise.all([
    SecureStore.getItemAsync(ACCESS_KEY), SecureStore.getItemAsync(REFRESH_KEY),
  ]);
  if (profile?.user?.auth_provider !== 'supabase' || !profile.baseUrl || !accessToken || !refreshToken) {
    await clearUnlocked();
    return null;
  }
  return { ...profile, accessToken, refreshToken };
}
async function saveUnlocked(session) {
  if (session?.user?.auth_provider !== 'supabase' || !session.baseUrl || !session.accessToken || !session.refreshToken) {
    throw new Error('Invalid authenticated session.');
  }
  const { accessToken, refreshToken, ...profile } = session;
  // A partial write must not restore mixed credentials on the next launch.
  await AsyncStorage.removeItem(SESSION_KEY);
  try {
    await SecureStore.setItemAsync(ACCESS_KEY, accessToken);
    await SecureStore.setItemAsync(REFRESH_KEY, refreshToken);
    await AsyncStorage.setItem(SESSION_KEY, JSON.stringify(profile));
    return session;
  } catch (error) {
    await clearUnlocked().catch(() => {});
    throw error;
  }
}
export const loadAuthSession = () => serialized(loadUnlocked);
export const saveAuthSession = session => serialized(() => saveUnlocked(session));
export const clearAuthSession = () => serialized(clearUnlocked);
export async function clearLegacyDemoUsers() {
  await AsyncStorage.removeItem('@nutrigoa/demo_users');
}
export async function clearLegacyAuthStorage() {
  await Promise.all([
    AsyncStorage.removeItem('@nutrigoa/auth_session'), clearLegacyDemoUsers(),
    SecureStore.deleteItemAsync('nutrigoa_access_token'),
    SecureStore.deleteItemAsync('nutrigoa_refresh_token'),
  ]);
}

// Deferred registration: token only, never a password. One pending account per device.
export async function loadPendingRegistration({ email, baseUrl }) {
  const raw = await SecureStore.getItemAsync(REGISTRATION_KEY);
  if (!raw) return null;
  let pending;
  try { pending = JSON.parse(raw); } catch { return null; }
  if (pending.expiresAt <= Date.now()) {
    await SecureStore.deleteItemAsync(REGISTRATION_KEY);
    return null;
  }
  return pending.email === normalizeEmail(email) && pending.baseUrl === normalizeBaseUrl(baseUrl)
    ? pending : null;
}
export async function discardPendingRegistration({ email, baseUrl }) {
  if (await loadPendingRegistration({ email, baseUrl })) {
    await SecureStore.deleteItemAsync(REGISTRATION_KEY);
  }
}
export async function signUpUser({ fullName, email, password, baseUrl }) {
  const cleanEmail = normalizeEmail(email);
  const result = await request(baseUrl, '/signup', {
    full_name: fullName.trim(), email: cleanEmail, password,
  });
  if (!result.ok) return result;
  if (!result.data?.success || !result.data?.registration_token) {
    return failure('Registration response was incomplete.');
  }
  try {
    await SecureStore.setItemAsync(REGISTRATION_KEY, JSON.stringify({
      email: cleanEmail, baseUrl: normalizeBaseUrl(baseUrl),
      token: result.data.registration_token,
      expiresAt: Date.now() + Number(result.data.expires_in_seconds || 86400) * 1000,
    }));
    return { ok: true, email: cleanEmail, message: result.data.message };
  } catch {
    return failure('Could not securely save registration. Please restart registration.');
  }
}
function makeChallenge(data, email, baseUrl, registrationToken) {
  if (!data?.challenge_token || data.otp_required !== true) throw new Error('Incomplete login challenge.');
  const now = Date.now();
  const seconds = Number(data.expires_in_seconds);
  if (!Number.isFinite(seconds) || seconds <= 0) throw new Error('Invalid challenge expiry.');
  return {
    challengeToken: data.challenge_token, email, baseUrl: normalizeBaseUrl(baseUrl),
    registrationToken, isFirstLogin: Boolean(data.is_first_login),
    expiresAt: now + seconds * 1000, resendAt: now + 60000,
    message: data.message || 'Verification code sent to your email.',
  };
}
export async function signInUser({ email, password, baseUrl, ignorePending = false }) {
  const cleanEmail = normalizeEmail(email);
  try {
    const pending = ignorePending ? null : await loadPendingRegistration({ email: cleanEmail, baseUrl });
    const result = await request(baseUrl, '/login', {
      email: cleanEmail, password, ...(pending ? { registration_token: pending.token } : {}),
    });
    if (!result.ok) return { ...result, hadPending: Boolean(pending) };
    return { ok: true, challenge: makeChallenge(result.data, cleanEmail, baseUrl, pending?.token || null) };
  } catch { return failure('Could not start verification. Please try again.'); }
}
export async function resendLoginOtp({ challenge }) {
  if (!challenge || Date.now() >= challenge.expiresAt) return failure('Challenge expired. Start sign-in again.');
  if (Date.now() < challenge.resendAt) return failure('Wait before requesting another code.');
  const result = await request(challenge.baseUrl, '/login/resend', { challenge_token: challenge.challengeToken });
  if (!result.ok) return result;
  try {
    const replacement = makeChallenge({ ...result.data, is_first_login: challenge.isFirstLogin,
      otp_required: result.data?.otp_required ?? true }, challenge.email, challenge.baseUrl, challenge.registrationToken);
    return { ok: true, challenge: replacement };
  } catch { return failure('Resend response incomplete. Start sign-in again.'); }
}
async function acceptSession(result, baseUrl) {
  if (!result.ok) return result;
  try {
    const session = createSession(result.data, baseUrl);
    await saveUnlocked(session);
    // Registration cleanup is best effort; verified session must remain usable.
    await discardPendingRegistration({ email: session.user.email, baseUrl }).catch(() => {});
    return { ok: true, session };
  } catch { return failure('Could not securely save your session. Please sign in again.'); }
}
export function verifyLoginOtp({ challenge, code, password }) {
  return serialized(async () => {
    if (!challenge || Date.now() >= challenge.expiresAt) return failure('Challenge expired. Start sign-in again.');
    if (!/^\d{6}$/.test(code)) return failure('Enter the 6-digit code.');
    const result = await request(challenge.baseUrl, '/login/verify', {
      challenge_token: challenge.challengeToken, code, password,
      ...(challenge.registrationToken ? { registration_token: challenge.registrationToken } : {}),
    });
    return acceptSession(result, challenge.baseUrl);
  });
}

export async function signInWithGoogle({ baseUrl }) {
  if (oauthBusy) return failure('Google sign-in is already running.');
  if (Platform.OS === 'web' || Constants.executionEnvironment === 'storeClient' || Constants.appOwnership === 'expo') {
    return failure('Google sign-in needs the installed NutriGoa development build, not Expo Go or web.');
  }
  oauthBusy = true;
  try {
    const start = await request(baseUrl, '/google/start');
    if (!start.ok) return start;
    const { authorization_url: authorizationUrl, transaction_token: transactionToken } = start.data || {};
    if (!authorizationUrl || !/^https:\/\//i.test(authorizationUrl) || !transactionToken) {
      return failure('Invalid Google authorization response.');
    }
    const browser = await WebBrowser.openAuthSessionAsync(authorizationUrl, REDIRECT);
    if (browser.type !== 'success') return failure('Google sign-in was cancelled.');
    if (browser.url.split('?')[0] !== REDIRECT || browser.url.includes('#')) {
      return failure('Unexpected Google callback.');
    }
    const params = Linking.parse(browser.url).queryParams || {};
    if (typeof params.code !== 'string' || !params.code || params.error) {
      return failure('Google did not return an authorization code.');
    }
    return await serialized(async () => acceptSession(await request(baseUrl, '/google/exchange', {
      transaction_token: transactionToken, code: params.code,
    }), baseUrl));
  } catch { return failure('Google sign-in could not be completed. Please try again.'); }
  finally { oauthBusy = false; }
}

async function refreshUnlocked(session) {
  const result = await request(session.baseUrl, '/refresh', { refresh_token: session.refreshToken });
  if (!result.ok) {
    if ([401, 403].includes(result.status)) await clearUnlocked();
    return result;
  }
  try {
    const renewed = createSession(result.data, session.baseUrl);
    if (renewed.user.user_id !== session.user.user_id) {
      await clearUnlocked();
      return failure('Session identity changed. Sign in again.', 401);
    }
    await saveUnlocked(renewed);
    return { ok: true, session: renewed };
  } catch { return failure('Could not save renewed session. Please sign in again.'); }
}
async function validUnlocked(baseUrl, force = false) {
  const session = await loadUnlocked();
  if (!session) return failure('Authentication required.', 401);
  if (baseUrl && normalizeBaseUrl(baseUrl) !== session.baseUrl) {
    return failure('Backend changed. Sign in again.', 401);
  }
  return force || Date.now() >= session.expiresAt - 60000
    ? refreshUnlocked(session) : { ok: true, session };
}
export function refreshAuthSession({ session, baseUrl } = {}) {
  return serialized(async () => {
    try {
      const current = await loadUnlocked();
      if (session && current && current.user.user_id !== session.user.user_id) return failure('Session changed.', 401);
      if (session && current && current.refreshToken !== session.refreshToken && Date.now() < current.expiresAt - 60000 &&
          normalizeBaseUrl(baseUrl || session.baseUrl) === current.baseUrl) return { ok: true, session: current };
      return await validUnlocked(baseUrl || session?.baseUrl, true);
    } catch { return failure('Could not refresh your session.'); }
  });
}
export function getValidSession({ baseUrl } = {}) {
  return serialized(async () => {
    try { return await validUnlocked(baseUrl); }
    catch { return failure('Could not read your session.'); }
  });
}
export function getCurrentUser({ baseUrl } = {}) {
  return serialized(async () => {
    try {
      let result = await validUnlocked(baseUrl);
      if (!result.ok) return result;
      let session = result.session;
      let profile = await request(session.baseUrl, '/me', undefined, session.accessToken, 'GET');
      if (profile.status === 401) {
        result = await refreshUnlocked(session);
        if (!result.ok) return result;
        session = result.session;
        profile = await request(session.baseUrl, '/me', undefined, session.accessToken, 'GET');
      }
      if (!profile.ok) {
        if ([401, 403].includes(profile.status)) await clearUnlocked();
        return profile;
      }
      if (profile.data?.user_id !== session.user.user_id || profile.data?.auth_provider !== 'supabase') {
        await clearUnlocked();
        return failure('Invalid user profile.', 401);
      }
      session = { ...session, user: profile.data };
      await saveUnlocked(session);
      return { ok: true, session, user: session.user };
    } catch { return failure('Unable to validate your session.'); }
  });
}
export function signOutUser() {
  return serialized(async () => {
    try {
      let session = await loadUnlocked();
      let result = { ok: true };
      if (session) {
        // Try the current token first; refresh once if expired/rejected.
        result = await request(session.baseUrl, '/logout', undefined, session.accessToken);
        if (result.status === 401) {
          const refreshed = await refreshUnlocked(session);
          if (refreshed.ok) {
            session = refreshed.session;
            result = await request(session.baseUrl, '/logout', undefined, session.accessToken);
          } else result = refreshed;
        }
      }
      await clearUnlocked();
      return { ok: true, warning: result.ok || [401, 403].includes(result.status) ? null :
        'Signed out on this device, but the server could not confirm logout.' };
    } catch { return failure('Unable to clear your saved session. Please try signing out again.'); }
  });
}

// Fail closed if another unchanged screen still imports an old auth function.
const retired = async () => failure('This authentication method is no longer supported.');
export const requestEmailOtp = retired;
export const verifyEmailOtp = retired;
export const signInWithDemoOAuth = retired;
export const syncClerkSessionWithBackend = retired;
