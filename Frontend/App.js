import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, AppState, StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { BotanicalLoader } from './src/components/BotanicalLoader';
import { BottomTabBar } from './src/components/BottomTabBar';
import { FadeView } from './src/components/Motion';
import { INITIAL_FOODS } from './src/data/foods';
import { AuthModal } from './src/screens/AuthModal';
import { FoodsScreen } from './src/screens/FoodsScreen';
import { HomeScreen } from './src/screens/HomeScreen';
import { ProfileScreen } from './src/screens/ProfileScreen';
import { ResultModal } from './src/screens/ResultModal';
import { ScanScreen } from './src/screens/ScanScreen';
import { DEFAULT_API_BASE_URL, getSupportedFoods, loadApiSettings, saveApiSettings } from './src/services/api';
import { clearLegacyAuthStorage, getCurrentUser, normalizeBaseUrl, signOutUser } from './src/services/auth';
import { ThemeProvider, useTheme } from './src/theme/ThemeContext';
import { FONT_SANS, FONT_SERIF } from './src/theme/typography';

function NutriGoaContent({
  isDemoMode, apiBaseUrl, authSession, onAuthSuccess, onSignOut, onSaveApiSettings,
  foods, foodsLoading, foodsError, refreshFoods,
}) {
  const { theme } = useTheme();
  const [activeTab, setActiveTab] = useState('home');
  const [resultState, setResultState] = useState(null);
  const [resultVisible, setResultVisible] = useState(false);
  const [authVisible, setAuthVisible] = useState(false);
  const [authInitialMode, setAuthInitialMode] = useState('signin');

  const handleOpenCatalogueFood = food => {
    setResultState({
      status: food.nutrition ? 'recognized' : 'missing_nutrition',
      isDemo: isDemoMode || Boolean(food.isIllustrativeDemo),
      food, confidence: null, nutrition: food.nutrition || null, fromCatalogue: true,
    });
    setResultVisible(true);
  };
  const handleScanResult = outcome => {
    setResultState({ ...outcome, fromCatalogue: false });
    setResultVisible(true);
  };
  const handleOpenAuth = (mode = 'signin') => {
    setAuthInitialMode(mode);
    setAuthVisible(true);
  };

  return (
    <View style={[styles.root, { backgroundColor: theme.background }]}>
      <StatusBar style={theme.statusBarStyle} />
      <View style={styles.screenBody}>
        {activeTab === 'home' ? (
          <HomeScreen foods={foods} isDemoMode={isDemoMode} currentUser={authSession?.user || null}
            onOpenAuth={handleOpenAuth} onNavigateTab={setActiveTab} onSelectFood={handleOpenCatalogueFood} />
        ) : activeTab === 'scan' ? (
          <ScanScreen isDemoMode={isDemoMode} apiBaseUrl={apiBaseUrl} currentUser={authSession?.user || null}
            onNavigateTab={setActiveTab} onAnalysisComplete={handleScanResult} />
        ) : activeTab === 'foods' ? (
          <FoodsScreen foods={foods} isDemoMode={isDemoMode} isLoading={foodsLoading} error={foodsError}
            currentUser={authSession?.user || null} onNavigateTab={setActiveTab}
            onRefresh={() => refreshFoods(isDemoMode, apiBaseUrl)} onSelectFood={handleOpenCatalogueFood} />
        ) : (
          <ProfileScreen isDemoMode={isDemoMode} apiBaseUrl={apiBaseUrl} onSaveApiSettings={onSaveApiSettings}
            currentUser={authSession?.user || null} isDemoSession={false} syncedToDb={Boolean(authSession?.syncedToDb)}
            onOpenAuth={handleOpenAuth} onSignOut={onSignOut} />
        )}
      </View>
      <BottomTabBar activeTab={activeTab} onSelectTab={setActiveTab} />
      <AuthModal visible={authVisible} initialMode={authInitialMode} apiBaseUrl={apiBaseUrl}
        onClose={() => setAuthVisible(false)} onAuthSuccess={session => {
          onAuthSuccess(session);
          setAuthVisible(false);
        }} />
      <ResultModal visible={resultVisible} result={resultState} onClose={() => setResultVisible(false)}
        onScanAnother={() => { setResultVisible(false); setActiveTab('scan'); }}
        onBrowseFoods={() => { setResultVisible(false); setActiveTab('foods'); }} />
    </View>
  );
}

function NutriGoaShell() {
  const { theme } = useTheme();
  const [isLaunching, setIsLaunching] = useState(true);
  const [isDemoMode, setIsDemoMode] = useState(true);
  const [apiBaseUrl, setApiBaseUrl] = useState(DEFAULT_API_BASE_URL);
  const [authSession, setAuthSession] = useState(null);
  const [foods, setFoods] = useState(INITIAL_FOODS);
  const [foodsLoading, setFoodsLoading] = useState(false);
  const [foodsError, setFoodsError] = useState(null);
  const revision = useRef(0);
  const authBusy = useRef(false);
  const profileCheckBusy = useRef(false);
  const sessionRef = useRef(null);
  const foodsRequest = useRef(0);

  const applySession = useCallback(session => {
    sessionRef.current = session;
    setAuthSession(session);
  }, []);
  const refreshFoods = useCallback(async (demoMode, baseUrl) => {
    const sequence = ++foodsRequest.current;
    setFoodsLoading(true);
    setFoodsError(null);
    try {
      const res = await getSupportedFoods({ useDemoMode: demoMode, baseUrl });
      if (sequence !== foodsRequest.current) return;
      setFoods(res.foods);
      setFoodsError(res.error);
    } catch {
      if (sequence === foodsRequest.current) setFoodsError('Could not load food catalogue.');
    } finally {
      if (sequence === foodsRequest.current) setFoodsLoading(false);
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    (async () => {
      const minSplash = new Promise(resolve => setTimeout(resolve, 900));
      try {
        const saved = await loadApiSettings();
        if (!mounted) return;
        const baseUrl = saved.baseUrl || DEFAULT_API_BASE_URL;
        setIsDemoMode(saved.useDemoMode);
        setApiBaseUrl(baseUrl);
        refreshFoods(saved.useDemoMode, baseUrl);
        await clearLegacyAuthStorage().catch(() => {});
        const result = await getCurrentUser({ baseUrl });
        if (mounted) applySession(result.ok ? result.session : null);
      } catch {
        if (mounted) applySession(null);
      } finally {
        await minSplash;
        if (mounted) setIsLaunching(false);
      }
    })();
    return () => { mounted = false; };
  }, [applySession, refreshFoods]);

  // Revalidate signed-in sessions when returning to the app and near expiry.
  useEffect(() => {
    if (isLaunching || !authSession) return undefined;
    let active = true;
    async function check() {
      if (profileCheckBusy.current || authBusy.current || !sessionRef.current) return;
      profileCheckBusy.current = true;
      const currentRevision = revision.current;
      try {
        const result = await getCurrentUser({ baseUrl: apiBaseUrl });
        if (!active || currentRevision !== revision.current) return;
        if (result.ok) applySession(result.session);
        else if ([401, 403].includes(result.status)) applySession(null);
        // A transient network error does not revoke a valid cached session.
        else if (Date.now() >= sessionRef.current.expiresAt) applySession(null);
      } finally { profileCheckBusy.current = false; }
    }
    const subscription = AppState.addEventListener('change', state => { if (state === 'active') check(); });
    const timer = setInterval(() => {
      if (AppState.currentState === 'active' && sessionRef.current && Date.now() >= sessionRef.current.expiresAt - 60000) check();
    }, 30000);
    return () => { active = false; subscription.remove(); clearInterval(timer); };
  }, [isLaunching, apiBaseUrl, Boolean(authSession), applySession]);

  const handleAuthSuccess = useCallback(session => {
    revision.current += 1;
    applySession(session); // auth.js already saved both tokens securely.
  }, [applySession]);

  const handleSignOut = useCallback(async () => {
    if (authBusy.current) return;
    authBusy.current = true;
    revision.current += 1;
    try {
      const result = await signOutUser();
      if (!result.ok) { Alert.alert('Sign-out failed', result.error); return; }
      applySession(null);
      if (result.warning) Alert.alert('Signed out locally', result.warning);
    } finally { authBusy.current = false; }
  }, [applySession]);

  const handleSaveApiSettings = async nextSettings => {
    if (authBusy.current) throw new Error('Authentication is busy. Please retry.');
    authBusy.current = true;
    try {
      const clean = await saveApiSettings(nextSettings);
      if (normalizeBaseUrl(clean.baseUrl) !== normalizeBaseUrl(apiBaseUrl)) {
        revision.current += 1;
        // Revoke using the old saved backend only; never send old tokens to a new URL.
        const result = await signOutUser();
        applySession(null);
        if (!result.ok || result.warning) Alert.alert('Backend changed', result.error || result.warning);
      }
      setIsDemoMode(clean.useDemoMode);
      setApiBaseUrl(clean.baseUrl);
      refreshFoods(clean.useDemoMode, clean.baseUrl);
      return clean;
    } finally { authBusy.current = false; }
  };

  if (isLaunching) {
    return (
      <View style={[styles.launchScreen, { backgroundColor: theme.background }]}>
        <StatusBar style={theme.statusBarStyle} />
        <FadeView triggerKey="launch" style={styles.launchCenter}>
          <BotanicalLoader size="lg" />
          <Text style={[styles.launchTitle, { color: theme.heading }]}>NutriGoa</Text>
          <Text style={[styles.launchSub, { color: theme.textMuted }]}>Everyday & Goan nutrition per 100 g</Text>
        </FadeView>
      </View>
    );
  }
  return <NutriGoaContent isDemoMode={isDemoMode} apiBaseUrl={apiBaseUrl} authSession={authSession}
    onAuthSuccess={handleAuthSuccess} onSignOut={handleSignOut} onSaveApiSettings={handleSaveApiSettings}
    foods={foods} foodsLoading={foodsLoading} foodsError={foodsError} refreshFoods={refreshFoods} />;
}

export default function App() {
  return <SafeAreaProvider><ThemeProvider><NutriGoaShell /></ThemeProvider></SafeAreaProvider>;
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  screenBody: { flex: 1 },
  launchScreen: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 24 },
  launchCenter: { alignItems: 'center', gap: 10 },
  launchTitle: { fontFamily: FONT_SERIF, fontSize: 30, fontWeight: '700', marginTop: 6 },
  launchSub: { fontFamily: FONT_SANS, fontSize: 13, letterSpacing: 0.3 },
});
