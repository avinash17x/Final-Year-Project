import AsyncStorage from '@react-native-async-storage/async-storage';
import { DEFAULT_API_BASE_URL } from './api';

const AUTH_SESSION_KEY = '@nutrigoa/auth_session';
const DEMO_USERS_KEY = '@nutrigoa/demo_users';
const AUTH_TIMEOUT_MS = 10000;
const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateEmail(email) {
  return EMAIL_REGEX.test((email || '').trim().toLowerCase());
}

export async function loadAuthSession() {
  try {
    const raw = await AsyncStorage.getItem(AUTH_SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !parsed.user || !parsed.user.email) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export async function saveAuthSession(session) {
  await AsyncStorage.setItem(AUTH_SESSION_KEY, JSON.stringify(session)).catch(() => {});
  return session;
}

export async function clearAuthSession() {
  await AsyncStorage.removeItem(AUTH_SESSION_KEY).catch(() => {});
}

async function loadDemoUsers() {
  try {
    const raw = await AsyncStorage.getItem(DEMO_USERS_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

async function fetchAuthJson(url, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), AUTH_TIMEOUT_MS);
  try {
    const res = await fetch(url, { ...options, signal: controller.signal });
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }
    return { res, data };
  } finally {
    clearTimeout(timer);
  }
}

function extractErrorMessage(data, fallback) {
  if (!data) return fallback;
  if (typeof data.detail === 'string') return data.detail;
  if (Array.isArray(data.detail) && data.detail[0]?.msg) {
    return data.detail[0].msg;
  }
  return fallback;
}

export async function signUpUser({
  fullName,
  email,
  password,
  useDemoMode = true,
  baseUrl = DEFAULT_API_BASE_URL,
}) {
  const cleanName = (fullName || '').trim().replace(/\s+/g, ' ');
  const cleanEmail = (email || '').trim().toLowerCase();

  if (cleanName.length < 2) {
    return { ok: false, error: 'Please enter your full name (at least 2 characters).' };
  }
  if (!validateEmail(cleanEmail)) {
    return { ok: false, error: 'Please enter a valid email address.' };
  }
  if (!password || password.length < 8) {
    return { ok: false, error: 'Password must be at least 8 characters long.' };
  }

  if (useDemoMode) {
    await new Promise((r) => setTimeout(r, 450));
    const users = await loadDemoUsers();
    if (users.some((u) => u.email === cleanEmail)) {
      return { ok: false, error: 'A local demo account with this email already exists.' };
    }
    const demoUser = {
      user_id: `demo_${Date.now()}`,
      full_name: cleanName,
      email: cleanEmail,
      is_active: true,
      created_at: new Date().toISOString(),
    };
    const nextUsers = [...users, { ...demoUser, password }];
    await AsyncStorage.setItem(DEMO_USERS_KEY, JSON.stringify(nextUsers)).catch(() => {});
    const session = { user: demoUser, accessToken: null, isDemo: true };
    await saveAuthSession(session);
    return { ok: true, session };
  }

  const cleanBase = (baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, '');
  try {
    const { res, data } = await fetchAuthJson(`${cleanBase}/api/auth/signup`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        full_name: cleanName,
        email: cleanEmail,
        password,
      }),
    });

    if (!res.ok) {
      return {
        ok: false,
        error: extractErrorMessage(data, `Could not create account (HTTP ${res.status}).`),
      };
    }

    const session = {
      user: data.user,
      accessToken: data.access_token,
      isDemo: false,
    };
    await saveAuthSession(session);
    return { ok: true, session };
  } catch (err) {
    return {
      ok: false,
      error:
        err?.name === 'AbortError'
          ? 'Sign up request timed out. Check your API connection.'
          : 'Could not reach the NutriGoa backend. Switch to Demo Mode in Profile to test locally.',
    };
  }
}

export async function signInUser({
  email,
  password,
  useDemoMode = true,
  baseUrl = DEFAULT_API_BASE_URL,
}) {
  const cleanEmail = (email || '').trim().toLowerCase();

  if (!validateEmail(cleanEmail)) {
    return { ok: false, error: 'Please enter a valid email address.' };
  }
  if (!password) {
    return { ok: false, error: 'Please enter your password.' };
  }

  if (useDemoMode) {
    await new Promise((r) => setTimeout(r, 450));
    const users = await loadDemoUsers();
    const match = users.find((u) => u.email === cleanEmail && u.password === password);
    if (!match) {
      return {
        ok: false,
        error: 'No matching local demo account found. Tap Sign Up to create one first.',
      };
    }
    const { password: _unused, ...safeUser } = match;
    const session = { user: safeUser, accessToken: null, isDemo: true };
    await saveAuthSession(session);
    return { ok: true, session };
  }

  const cleanBase = (baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, '');
  try {
    const { res, data } = await fetchAuthJson(`${cleanBase}/api/auth/signin`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        email: cleanEmail,
        password,
      }),
    });

    if (!res.ok) {
      return {
        ok: false,
        error: extractErrorMessage(data, `Sign in failed (HTTP ${res.status}).`),
      };
    }

    const session = {
      user: data.user,
      accessToken: data.access_token,
      isDemo: false,
    };
    await saveAuthSession(session);
    return { ok: true, session };
  } catch (err) {
    return {
      ok: false,
      error:
        err?.name === 'AbortError'
          ? 'Sign in request timed out. Check your API connection.'
          : 'Could not reach the NutriGoa backend. Switch to Demo Mode in Profile to test locally.',
    };
  }
}

export async function signInWithDemoOAuth(provider) {
  await new Promise((r) => setTimeout(r, 450));
  const label = provider === 'oauth_github' ? 'GitHub' : 'Google';
  const demoUser = {
    user_id: `demo_${provider}_${Date.now()}`,
    auth_provider: `demo_${provider}`,
    full_name: `Asha (${label} Demo)`,
    email: `asha.${label.toLowerCase()}@demo.local`,
    is_active: true,
    created_at: new Date().toISOString(),
  };
  const session = { user: demoUser, accessToken: null, isDemo: true };
  await saveAuthSession(session);
  return { ok: true, session };
}

export async function syncClerkSessionWithBackend({
  accessToken,
  fullName,
  email,
  avatarUrl,
  oauthProvider,
  username,
  baseUrl = DEFAULT_API_BASE_URL,
}) {
  if (!accessToken) {
    return { ok: false, error: 'Missing Clerk session token.' };
  }
  const cleanBase = (baseUrl || DEFAULT_API_BASE_URL).trim().replace(/\/+$/, '');
  try {
    const { res, data } = await fetchAuthJson(`${cleanBase}/api/auth/clerk/sync`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify({
        full_name: fullName || null,
        email: email || null,
        avatar_url: avatarUrl || null,
        oauth_provider: oauthProvider || null,
        username: username || null,
      }),
    });
    if (!res.ok) {
      return {
        ok: false,
        error: extractErrorMessage(data, `Clerk sync failed (HTTP ${res.status}).`),
      };
    }
    return { ok: true, user: data };
  } catch {
    return { ok: false, error: 'Could not reach backend to sync Clerk profile.' };
  }
}
