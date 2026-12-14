import React, { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { BotanicalLoader } from './src/components/BotanicalLoader';
import { BottomTabBar } from './src/components/BottomTabBar';
import {
  NutriGoaClerkProvider,
  useClerkAuthBridge,
} from './src/components/ClerkAuthContext';
import { FadeView } from './src/components/Motion';
import { INITIAL_FOODS } from './src/data/foods';
import { AuthModal } from './src/screens/AuthModal';
import { FoodsScreen } from './src/screens/FoodsScreen';
import { HomeScreen } from './src/screens/HomeScreen';
import { ProfileScreen } from './src/screens/ProfileScreen';
import { ResultModal } from './src/screens/ResultModal';
import { ScanScreen } from './src/screens/ScanScreen';
import {
  DEFAULT_API_BASE_URL,
  getSupportedFoods,
  loadApiSettings,
  saveApiSettings,
} from './src/services/api';
import {
  clearAuthSession,
  loadAuthSession,
  saveAuthSession,
} from './src/services/auth';
import { ThemeProvider, useTheme } from './src/theme/ThemeContext';
import { FONT_SANS, FONT_SERIF } from './src/theme/typography';

function NutriGoaContent({
  isDemoMode,
  apiBaseUrl,
  authSession,
  setAuthSession,
  onSaveApiSettings,
  foods,
  foodsLoading,
  foodsError,
  refreshFoods,
}) {
  const { theme } = useTheme();
  const { isClerkSignedIn, signOutClerk } = useClerkAuthBridge();
  const [activeTab, setActiveTab] = useState('home');

  const [resultState, setResultState] = useState(null);
  const [resultVisible, setResultVisible] = useState(false);

  const [authVisible, setAuthVisible] = useState(false);
  const [authInitialMode, setAuthInitialMode] = useState('signin');

  const handleOpenCatalogueFood = (food) => {
    setResultState({
      status: food.nutrition ? 'recognized' : 'missing_nutrition',
      isDemo: isDemoMode || Boolean(food.isIllustrativeDemo),
      food,
      confidence: null,
      nutrition: food.nutrition || null,
      fromCatalogue: true,
    });
    setResultVisible(true);
  };

  const handleScanResult = (outcome) => {
    setResultState({
      ...outcome,
      fromCatalogue: false,
    });
    setResultVisible(true);
  };

  const handleOpenAuth = (mode = 'signin') => {
    setAuthInitialMode(mode);
    setAuthVisible(true);
  };

  const handleSignOut = async () => {
    if (isClerkSignedIn) {
      await signOutClerk().catch(() => {});
    }
    await clearAuthSession();
    setAuthSession(null);
  };

  return (
    <View style={[styles.root, { backgroundColor: theme.background }]}>
      <StatusBar style={theme.statusBarStyle} />

      <View style={styles.screenBody}>
        {activeTab === 'home' ? (
          <HomeScreen
            foods={foods}
            isDemoMode={isDemoMode}
            currentUser={authSession?.user || null}
            onOpenAuth={handleOpenAuth}
            onNavigateTab={setActiveTab}
            onSelectFood={handleOpenCatalogueFood}
          />
        ) : activeTab === 'scan' ? (
          <ScanScreen
            isDemoMode={isDemoMode}
            apiBaseUrl={apiBaseUrl}
            currentUser={authSession?.user || null}
            onNavigateTab={setActiveTab}
            onAnalysisComplete={handleScanResult}
          />
        ) : activeTab === 'foods' ? (
          <FoodsScreen
            foods={foods}
            isDemoMode={isDemoMode}
            isLoading={foodsLoading}
            error={foodsError}
            currentUser={authSession?.user || null}
            onNavigateTab={setActiveTab}
            onRefresh={() => refreshFoods(isDemoMode, apiBaseUrl)}
            onSelectFood={handleOpenCatalogueFood}
          />
        ) : (
          <ProfileScreen
            isDemoMode={isDemoMode}
            apiBaseUrl={apiBaseUrl}
            onSaveApiSettings={onSaveApiSettings}
            currentUser={authSession?.user || null}
            isDemoSession={Boolean(authSession?.isDemo)}
            syncedToDb={Boolean(authSession?.syncedToDb || (!authSession?.isDemo && authSession?.user?.auth_provider === 'local'))}
            onOpenAuth={handleOpenAuth}
            onSignOut={handleSignOut}
          />
        )}
      </View>

      <BottomTabBar activeTab={activeTab} onSelectTab={setActiveTab} />

      <AuthModal
        visible={authVisible}
        initialMode={authInitialMode}
        isDemoMode={isDemoMode}
        apiBaseUrl={apiBaseUrl}
        onClose={() => setAuthVisible(false)}
        onAuthSuccess={(session) => {
          setAuthSession(session);
          setAuthVisible(false);
        }}
      />

      <ResultModal
        visible={resultVisible}
        result={resultState}
        onClose={() => setResultVisible(false)}
        onScanAnother={() => {
          setResultVisible(false);
          setActiveTab('scan');
        }}
        onBrowseFoods={() => {
          setResultVisible(false);
          setActiveTab('foods');
        }}
      />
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

  const refreshFoods = useCallback(async (demoMode, baseUrl) => {
    setFoodsLoading(true);
    setFoodsError(null);
    const res = await getSupportedFoods({
      useDemoMode: demoMode,
      baseUrl,
    });
    setFoods(res.foods);
    setFoodsError(res.error);
    setFoodsLoading(false);
  }, []);

  useEffect(() => {
    let mounted = true;
    const minSplashDelay = new Promise((resolve) => setTimeout(resolve, 900));

    Promise.all([loadApiSettings(), loadAuthSession(), minSplashDelay]).then(
      ([saved, savedSession]) => {
        if (!mounted) return;
        setIsDemoMode(saved.useDemoMode);
        setApiBaseUrl(saved.baseUrl);
        setAuthSession(savedSession);
        refreshFoods(saved.useDemoMode, saved.baseUrl);
        setIsLaunching(false);
      }
    );

    return () => {
      mounted = false;
    };
  }, [refreshFoods]);

  const handleSaveApiSettings = async (nextSettings) => {
    const clean = await saveApiSettings(nextSettings);
    setIsDemoMode(clean.useDemoMode);
    setApiBaseUrl(clean.baseUrl);
    refreshFoods(clean.useDemoMode, clean.baseUrl);
    return clean;
  };

  const handleClerkSyncedSession = useCallback((session) => {
    saveAuthSession(session);
    setAuthSession(session);
  }, []);

  const handleClerkSignedOut = useCallback(() => {
    clearAuthSession();
    setAuthSession((prev) => (prev?.isClerk ? null : prev));
  }, []);

  if (isLaunching) {
    return (
      <View style={[styles.launchScreen, { backgroundColor: theme.background }]}>
        <StatusBar style={theme.statusBarStyle} />
        <FadeView triggerKey="launch" style={styles.launchCenter}>
          <BotanicalLoader size="lg" />
          <Text style={[styles.launchTitle, { color: theme.heading }]}>
            NutriGoa
          </Text>
          <Text style={[styles.launchSub, { color: theme.textMuted }]}>
            Everyday & Goan nutrition per 100 g
          </Text>
        </FadeView>
      </View>
    );
  }

  return (
    <NutriGoaClerkProvider
      apiBaseUrl={apiBaseUrl}
      isDemoMode={isDemoMode}
      onSyncedSession={handleClerkSyncedSession}
      onSignedOut={handleClerkSignedOut}
    >
      <NutriGoaContent
        isDemoMode={isDemoMode}
        apiBaseUrl={apiBaseUrl}
        authSession={authSession}
        setAuthSession={setAuthSession}
        onSaveApiSettings={handleSaveApiSettings}
        foods={foods}
        foodsLoading={foodsLoading}
        foodsError={foodsError}
        refreshFoods={refreshFoods}
      />
    </NutriGoaClerkProvider>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <NutriGoaShell />
      </ThemeProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  screenBody: {
    flex: 1,
  },
  launchScreen: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 24,
  },
  launchCenter: {
    alignItems: 'center',
    gap: 10,
  },
  launchTitle: {
    fontFamily: FONT_SERIF,
    fontSize: 30,
    fontWeight: '700',
    marginTop: 6,
  },
  launchSub: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    letterSpacing: 0.3,
  },
});
