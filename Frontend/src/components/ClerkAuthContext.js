import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef } from 'react';
import { Platform } from 'react-native';
import { ClerkProvider, useAuth, useSSO, useUser } from '@clerk/expo';
import { useSignIn, useSignUp } from '@clerk/expo/legacy';
import { tokenCache } from '@clerk/expo/token-cache';
import * as AuthSession from 'expo-auth-session';
import * as WebBrowser from 'expo-web-browser';
import { syncClerkSessionWithBackend } from '../services/auth';

WebBrowser.maybeCompleteAuthSession();

const PUBLISHABLE_KEY = (
  process.env.EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY || ''
).trim();

export const CLERK_ENABLED = Boolean(PUBLISHABLE_KEY);

const DEFAULT_CONTEXT = {
  clerkConfigured: false,
  isClerkLoaded: true,
  isClerkSignedIn: false,
  signInWithOAuth: async () => ({
    ok: false,
    error: 'Clerk is not configured. Add EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY in Frontend/.env.',
  }),
  signInWithEmail: async () => ({
    ok: false,
    error: 'Clerk is not configured.',
  }),
  signUpWithEmail: async () => ({
    ok: false,
    error: 'Clerk is not configured.',
  }),
  verifyEmailCode: async () => ({
    ok: false,
    error: 'Clerk is not configured.',
  }),
  signOutClerk: async () => {},
};

const ClerkAuthContext = createContext(DEFAULT_CONTEXT);

function getClerkErrorMessage(err, fallback) {
  const clerkErr = err?.errors?.[0];
  if (clerkErr?.longMessage) return clerkErr.longMessage;
  if (clerkErr?.message) return clerkErr.message;
  if (err?.message) return err.message;
  return fallback;
}

function ClerkHookBridge({
  children,
  apiBaseUrl,
  isDemoMode,
  onSyncedSession,
  onSignedOut,
}) {
  const { isLoaded, isSignedIn, getToken, signOut } = useAuth();
  const { user } = useUser();
  const { startSSOFlow } = useSSO();
  const { isLoaded: signInLoaded, signIn, setActive: setSignInActive } = useSignIn();
  const { isLoaded: signUpLoaded, signUp, setActive: setSignUpActive } = useSignUp();

  const lastSyncedUserIdRef = useRef(null);

  useEffect(() => {
    if (Platform.OS !== 'android') return undefined;
    WebBrowser.warmUpAsync().catch(() => {});
    return () => {
      WebBrowser.coolDownAsync().catch(() => {});
    };
  }, []);

  useEffect(() => {
    let active = true;
    if (!isLoaded) return undefined;

    if (!isSignedIn || !user) {
      if (lastSyncedUserIdRef.current) {
        lastSyncedUserIdRef.current = null;
        onSignedOut?.();
      }
      return undefined;
    }

    (async () => {
      const token = await getToken().catch(() => null);
      if (!active) return;

      const primaryEmail =
        user.primaryEmailAddress?.emailAddress ||
        user.emailAddresses?.[0]?.emailAddress ||
        '';
      const fullName =
        user.fullName ||
        [user.firstName, user.lastName].filter(Boolean).join(' ') ||
        primaryEmail.split('@')[0] ||
        'NutriGoa User';
      const avatarUrl = user.imageUrl || null;
      const rawProvider = user.externalAccounts?.[0]?.provider || 'email';
      const oauthProvider = rawProvider.replace(/^oauth_/, '').toLowerCase();
      const username = user.username || null;

      let backendUser = null;
      if (token) {
        const synced = await syncClerkSessionWithBackend({
          accessToken: token,
          fullName,
          email: primaryEmail,
          avatarUrl,
          oauthProvider,
          username,
          baseUrl: apiBaseUrl,
        });
        if (synced.ok) {
          backendUser = synced.user;
        }
      }

      if (!active) return;
      lastSyncedUserIdRef.current = user.id;
      onSyncedSession?.({
        user: backendUser || {
          user_id: user.id,
          clerk_user_id: user.id,
          auth_provider: 'clerk',
          oauth_provider: oauthProvider,
          username,
          full_name: fullName,
          email: primaryEmail,
          avatar_url: avatarUrl,
          is_active: true,
        },
        accessToken: token,
        isDemo: false,
        isClerk: true,
        syncedToDb: Boolean(backendUser),
      });
    })();

    return () => {
      active = false;
    };
  }, [isLoaded, isSignedIn, user, getToken, apiBaseUrl, isDemoMode, onSyncedSession, onSignedOut]);

  const signInWithOAuth = useCallback(
    async (strategy) => {
      try {
        const redirectUrl = AuthSession.makeRedirectUri({
          scheme: 'nutrigoa',
          path: 'sso-callback',
        });

        const { createdSessionId, setActive, authSessionResult } =
          await startSSOFlow({
            strategy,
            redirectUrl,
          });

        if (createdSessionId && setActive) {
          await setActive({ session: createdSessionId });
          return { ok: true };
        }

        if (authSessionResult?.type === 'cancel' || authSessionResult?.type === 'dismiss') {
          return { ok: false, error: 'Sign-in was cancelled.' };
        }

        return {
          ok: false,
          error:
            'Additional sign-in steps are required in Clerk Dashboard for this provider.',
        };
      } catch (err) {
        return {
          ok: false,
          error: getClerkErrorMessage(err, 'Social sign-in could not be completed.'),
        };
      }
    },
    [startSSOFlow]
  );

  const signInWithEmail = useCallback(
    async (email, password) => {
      if (!signInLoaded || !signIn) {
        return { ok: false, error: 'Clerk sign-in is still initializing.' };
      }
      try {
        const attempt = await signIn.create({
          identifier: email.trim().toLowerCase(),
          password,
        });
        if (attempt.status === 'complete') {
          await setSignInActive({ session: attempt.createdSessionId });
          return { ok: true };
        }
        return {
          ok: false,
          error: 'Additional verification is required to complete sign-in.',
        };
      } catch (err) {
        return {
          ok: false,
          error: getClerkErrorMessage(err, 'Invalid email or password.'),
        };
      }
    },
    [signInLoaded, signIn, setSignInActive]
  );

  const signUpWithEmail = useCallback(
    async ({ fullName, email, password }) => {
      if (!signUpLoaded || !signUp) {
        return { ok: false, error: 'Clerk sign-up is still initializing.' };
      }
      const parts = (fullName || '').trim().split(/\s+/);
      const firstName = parts[0] || undefined;
      const lastName = parts.length > 1 ? parts.slice(1).join(' ') : undefined;

      try {
        const result = await signUp.create({
          firstName,
          lastName,
          emailAddress: email.trim().toLowerCase(),
          password,
        });

        if (result.status === 'complete') {
          await setSignUpActive({ session: result.createdSessionId });
          return { ok: true, needsVerification: false };
        }

        await signUp.prepareEmailAddressVerification({ strategy: 'email_code' });
        return { ok: true, needsVerification: true };
      } catch (err) {
        return {
          ok: false,
          error: getClerkErrorMessage(err, 'Could not create Clerk account.'),
        };
      }
    },
    [signUpLoaded, signUp, setSignUpActive]
  );

  const verifyEmailCode = useCallback(
    async (code) => {
      if (!signUpLoaded || !signUp) {
        return { ok: false, error: 'Verification session is not ready.' };
      }
      try {
        const attempt = await signUp.attemptEmailAddressVerification({
          code: code.trim(),
        });
        if (attempt.status === 'complete') {
          await setSignUpActive({ session: attempt.createdSessionId });
          return { ok: true };
        }
        return { ok: false, error: 'Verification code could not be confirmed.' };
      } catch (err) {
        return {
          ok: false,
          error: getClerkErrorMessage(err, 'Invalid verification code.'),
        };
      }
    },
    [signUpLoaded, signUp, setSignUpActive]
  );

  const signOutClerk = useCallback(async () => {
    lastSyncedUserIdRef.current = null;
    await signOut();
  }, [signOut]);

  const value = useMemo(
    () => ({
      clerkConfigured: true,
      isClerkLoaded: isLoaded,
      isClerkSignedIn: Boolean(isSignedIn),
      signInWithOAuth,
      signInWithEmail,
      signUpWithEmail,
      verifyEmailCode,
      signOutClerk,
    }),
    [
      isLoaded,
      isSignedIn,
      signInWithOAuth,
      signInWithEmail,
      signUpWithEmail,
      verifyEmailCode,
      signOutClerk,
    ]
  );

  return (
    <ClerkAuthContext.Provider value={value}>
      {children}
    </ClerkAuthContext.Provider>
  );
}

export function NutriGoaClerkProvider({
  children,
  apiBaseUrl,
  isDemoMode,
  onSyncedSession,
  onSignedOut,
}) {
  if (!CLERK_ENABLED) {
    return (
      <ClerkAuthContext.Provider value={DEFAULT_CONTEXT}>
        {children}
      </ClerkAuthContext.Provider>
    );
  }

  return (
    <ClerkProvider publishableKey={PUBLISHABLE_KEY} tokenCache={tokenCache}>
      <ClerkHookBridge
        apiBaseUrl={apiBaseUrl}
        isDemoMode={isDemoMode}
        onSyncedSession={onSyncedSession}
        onSignedOut={onSignedOut}
      >
        {children}
      </ClerkHookBridge>
    </ClerkProvider>
  );
}

export function useClerkAuthBridge() {
  return useContext(ClerkAuthContext);
}
