
import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react';

import {
  Alert,
  AppState,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { StatusBar } from 'expo-status-bar';

import {
  SafeAreaProvider,
} from 'react-native-safe-area-context';

import {
  BotanicalLoader,
} from './src/components/BotanicalLoader';

import {
  BottomTabBar,
} from './src/components/BottomTabBar';

import {
  FadeView,
} from './src/components/Motion';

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
  clearLegacyAuthStorage,
  getCurrentUser,
  normalizeBaseUrl,
  signOutUser,
} from './src/services/auth';

import {
  ThemeProvider,
  useTheme,
} from './src/theme/ThemeContext';

import {
  FONT_SANS,
  FONT_SERIF,
} from './src/theme/typography';

/**
 * Create a stable identifier for the current
 * catalogue configuration.
 */
function getCatalogueKey(demoMode, baseUrl) {
  return JSON.stringify([
    Boolean(demoMode),
    normalizeBaseUrl(baseUrl),
  ]);
}

/**
 * Validate catalogue records before exposing
 * them to application screens.
 */
function sanitizeCatalogue(foods, demoMode) {
  if (!Array.isArray(foods)) {
    return [];
  }

  const seenIds = new Set();

  return foods.filter((food) => {
    if (
      !food ||
      typeof food.food_id !== 'string' ||
      !food.food_id.trim() ||
      typeof food.food_name !== 'string' ||
      !food.food_name.trim() ||
      food.is_active === false
    ) {
      return false;
    }

    // Never allow illustrative demo records
    // to enter the live catalogue.
    if (!demoMode && food.isIllustrativeDemo) {
      return false;
    }

    // Prevent duplicate food IDs.
    if (seenIds.has(food.food_id)) {
      return false;
    }

    seenIds.add(food.food_id);

    return true;
  });
}

/**
 * Main application content.
 *
 * Handles:
 * - Tab navigation
 * - Authentication modal
 * - Recognition result modal
 * - Catalogue food selection
 * - Shared catalogue state
 */
function NutriGoaContent({
  isDemoMode,
  apiBaseUrl,
  authSession,
  onAuthSuccess,
  onSignOut,
  onSaveApiSettings,
  foods,
  foodsLoading,
  foodsError,
  refreshFoods,
}) {
  const { theme } = useTheme();

  const [activeTab, setActiveTab] =
    useState('home');

  const [resultState, setResultState] =
    useState(null);

  const [resultVisible, setResultVisible] =
    useState(false);

  const [authVisible, setAuthVisible] =
    useState(false);

  const [authInitialMode, setAuthInitialMode] =
    useState('signin');

  const catalogueKey = getCatalogueKey(
    isDemoMode,
    apiBaseUrl
  );

  // Invalidate result data when switching
  // between demo/live modes or backend URLs.
  useEffect(() => {
    setResultVisible(false);
    setResultState(null);
  }, [catalogueKey]);

  /**
   * Close and clear the current result.
   */
  const handleCloseResult = () => {
    setResultVisible(false);
    setResultState(null);
  };

  /**
   * Open nutrition details from the current
   * supported food catalogue.
   */
  const handleOpenCatalogueFood = (food) => {
    if (
      !food ||
      !food.food_id ||
      foodsLoading ||
      foodsError
    ) {
      return;
    }

    // Resolve the record from the current catalogue
    // instead of trusting an older screen object.
    const currentFood = foods.find(
      (item) => item.food_id === food.food_id
    );

    if (!currentFood) {
      return;
    }

    // Additional demo/live separation.
    if (
      !isDemoMode &&
      currentFood.isIllustrativeDemo
    ) {
      return;
    }

    setResultState({
      status: currentFood.nutrition
        ? 'recognized'
        : 'missing_nutrition',

      isDemo:
        isDemoMode ||
        Boolean(currentFood.isIllustrativeDemo),

      food: currentFood,

      confidence: null,

      nutrition:
        currentFood.nutrition || null,

      fromCatalogue: true,

      catalogueKey,
    });

    setResultVisible(true);
  };

  /**
   * Open a recognition result from ScanScreen.
   */
  const handleScanResult = (outcome) => {
    if (!outcome || typeof outcome !== 'object') {
      return;
    }

    // Prevent demo recognition results from
    // being presented in live mode.
    if (
      !isDemoMode &&
      (
        outcome.isDemo ||
        outcome.food?.isIllustrativeDemo
      )
    ) {
      return;
    }

    setResultState({
      ...outcome,
      fromCatalogue: false,
      catalogueKey,
    });

    setResultVisible(true);
  };

  /**
   * Open authentication modal.
   */
  const handleOpenAuth = (mode = 'signin') => {
    setAuthInitialMode(mode);
    setAuthVisible(true);
  };

  /**
   * Shared catalogue refresh handler.
   */
  const handleRefreshCatalogue = () => {
    return refreshFoods(
      isDemoMode,
      apiBaseUrl
    );
  };

  // Hide any result associated with a different
  // application configuration immediately.
  const canDisplayResult =
    resultVisible &&
    resultState?.catalogueKey === catalogueKey;

  return (
    <View
      style={[
        styles.root,
        {
          backgroundColor: theme.background,
        },
      ]}
    >
      <StatusBar
        style={theme.statusBarStyle}
      />

      {/* Active Application Screen */}
      <View style={styles.screenBody}>
        {activeTab === 'home' ? (
          <HomeScreen
            foods={foods}
            isDemoMode={isDemoMode}
            isLoading={foodsLoading}
            error={foodsError}
            currentUser={
              authSession?.user || null
            }
            onOpenAuth={handleOpenAuth}
            onNavigateTab={setActiveTab}
            onSelectFood={
              handleOpenCatalogueFood
            }
            onRefresh={
              handleRefreshCatalogue
            }
          />
        ) : activeTab === 'scan' ? (
          <ScanScreen
            key={catalogueKey}
            isDemoMode={isDemoMode}
            apiBaseUrl={apiBaseUrl}
            currentUser={
              authSession?.user || null
            }
            onNavigateTab={setActiveTab}
            onAnalysisComplete={
              handleScanResult
            }
          />
        ) : activeTab === 'foods' ? (
          <FoodsScreen
            foods={foods}
            isDemoMode={isDemoMode}
            isLoading={foodsLoading}
            error={foodsError}
            currentUser={
              authSession?.user || null
            }
            onNavigateTab={setActiveTab}
            onRefresh={
              handleRefreshCatalogue
            }
            onSelectFood={
              handleOpenCatalogueFood
            }
          />
        ) : (
          <ProfileScreen
            isDemoMode={isDemoMode}
            apiBaseUrl={apiBaseUrl}
            onSaveApiSettings={
              onSaveApiSettings
            }
            currentUser={
              authSession?.user || null
            }
            isDemoSession={false}
            syncedToDb={
              Boolean(authSession?.syncedToDb)
            }
            onOpenAuth={handleOpenAuth}
            onSignOut={onSignOut}
          />
        )}
      </View>

      {/* Bottom Navigation */}
      <BottomTabBar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
      />

      {/* Authentication Modal */}
      <AuthModal
        visible={authVisible}
        initialMode={authInitialMode}
        apiBaseUrl={apiBaseUrl}
        onClose={() => {
          setAuthVisible(false);
        }}
        onAuthSuccess={(session) => {
          onAuthSuccess(session);
          setAuthVisible(false);
        }}
      />

      {/* Recognition and Nutrition Modal */}
      <ResultModal
        visible={Boolean(canDisplayResult)}
        result={resultState}
        onClose={handleCloseResult}
        onScanAnother={() => {
          handleCloseResult();
          setActiveTab('scan');
        }}
        onBrowseFoods={() => {
          handleCloseResult();
          setActiveTab('foods');
        }}
      />
    </View>
  );
}

/**
 * Application shell.
 *
 * Owns:
 * - API configuration
 * - Authentication session
 * - Catalogue data
 * - Request sequencing
 * - Application startup
 */
function NutriGoaShell() {
  const { theme } = useTheme();

  // Application startup
  const [isLaunching, setIsLaunching] =
    useState(true);

  // API configuration
  const [isDemoMode, setIsDemoMode] =
    useState(true);

  const [apiBaseUrl, setApiBaseUrl] =
    useState(DEFAULT_API_BASE_URL);

  // Authentication session
  const [authSession, setAuthSession] =
    useState(null);

  // Central catalogue state.
  // Never initialize with illustrative records.
  const [catalogue, setCatalogue] = useState({
    key: null,
    foods: [],
    loading: true,
    error: null,
  });

  // Existing authentication protection.
  const revision = useRef(0);

  const authBusy = useRef(false);

  const profileCheckBusy = useRef(false);

  const sessionRef = useRef(null);

  // Catalogue request sequence.
  const foodsRequest = useRef(0);

  // Track the current catalogue configuration.
  const currentCatalogueKey = useRef(
    getCatalogueKey(
      true,
      DEFAULT_API_BASE_URL
    )
  );

  /**
   * Apply the authenticated session.
   *
   * Keep the session reference and React state
   * synchronized.
   */
  const applySession = useCallback((session) => {
    sessionRef.current = session;

    setAuthSession(session);
  }, []);

  /**
   * Fetch the supported food catalogue.
   *
   * Guarantees:
   * - Previous catalogue is cleared on refresh.
   * - Only the latest request may update state.
   * - Responses must match current configuration.
   * - Failed requests never retain previous foods.
   * - Live mode never substitutes demo records.
   */
  const refreshFoods = useCallback(
    async (demoMode, baseUrl) => {
      const requestKey = getCatalogueKey(
        demoMode,
        baseUrl
      );

      // Ignore refresh attempts for outdated
      // application configurations.
      if (
        requestKey !== currentCatalogueKey.current
      ) {
        return;
      }

      const sequence = ++foodsRequest.current;

      const isCurrentRequest = () => {
        return (
          sequence === foodsRequest.current &&
          requestKey === currentCatalogueKey.current
        );
      };

      // Clear previous records immediately.
      setCatalogue({
        key: requestKey,
        foods: [],
        loading: true,
        error: null,
      });

      try {
        const response = await getSupportedFoods({
          useDemoMode: demoMode,
          baseUrl,
        });

        // Discard outdated responses.
        if (!isCurrentRequest()) {
          return;
        }

        // Explicit API failure.
        if (!response || response.error) {
          setCatalogue({
            key: requestKey,
            foods: [],
            loading: false,
            error:
              response?.error ||
              'Could not load food catalogue.',
          });

          return;
        }

        // Invalid response format.
        if (!Array.isArray(response.foods)) {
          setCatalogue({
            key: requestKey,
            foods: [],
            loading: false,
            error:
              'The backend returned an invalid food catalogue.',
          });

          return;
        }

        // Validate records before storing them.
        const safeFoods = sanitizeCatalogue(
          response.foods,
          demoMode
        );

        // Reject unexpected illustrative records
        // in a live backend response.
        if (
          !demoMode &&
          response.foods.some(
            (food) => food?.isIllustrativeDemo
          )
        ) {
          setCatalogue({
            key: requestKey,
            foods: [],
            loading: false,
            error:
              'Unexpected demo records received in live mode.',
          });

          return;
        }

        // Successful catalogue response.
        setCatalogue({
          key: requestKey,
          foods: safeFoods,
          loading: false,
          error: null,
        });
      } catch (error) {
        if (!isCurrentRequest()) {
          return;
        }

        setCatalogue({
          key: requestKey,
          foods: [],
          loading: false,
          error:
            'Could not load food catalogue. Check your connection and retry.',
        });
      }
    },
    []
  );

  /**
   * Apply API configuration and reload catalogue.
   *
   * Invalidates all previous catalogue requests
   * before changing the application configuration.
   */
  const applyApiConfiguration = useCallback(
    (demoMode, baseUrl) => {
      const nextDemoMode = Boolean(demoMode);

      const nextBaseUrl =
        baseUrl || DEFAULT_API_BASE_URL;

      const nextKey = getCatalogueKey(
        nextDemoMode,
        nextBaseUrl
      );

      // Invalidate any outstanding requests.
      foodsRequest.current += 1;

      currentCatalogueKey.current = nextKey;

      // Clear old data before loading new data.
      setCatalogue({
        key: nextKey,
        foods: [],
        loading: true,
        error: null,
      });

      setIsDemoMode(nextDemoMode);

      setApiBaseUrl(nextBaseUrl);

      return refreshFoods(
        nextDemoMode,
        nextBaseUrl
      );
    },
    [refreshFoods]
  );

  /**
   * Application startup.
   *
   * Restore API configuration, load the catalogue,
   * and restore the existing authentication session.
   */
  useEffect(() => {
    let mounted = true;

    (async () => {
      const minSplash = new Promise((resolve) => {
        setTimeout(resolve, 900);
      });

      try {
        let saved;

        try {
          saved = await loadApiSettings();
        } catch {
          // Use the existing default configuration
          // if saved settings cannot be restored.
          saved = {
            useDemoMode: true,
            baseUrl: DEFAULT_API_BASE_URL,
          };
        }

        if (!mounted) {
          return;
        }

        const baseUrl =
          saved.baseUrl || DEFAULT_API_BASE_URL;

        // Start catalogue loading independently
        // of authentication restoration.
        applyApiConfiguration(
          saved.useDemoMode,
          baseUrl
        );

        await clearLegacyAuthStorage().catch(
          () => { }
        );

        const result = await getCurrentUser({
          baseUrl,
        });

        if (mounted) {
          applySession(
            result.ok
              ? result.session
              : null
          );
        }
      } catch {
        if (mounted) {
          applySession(null);
        }
      } finally {
        await minSplash;

        if (mounted) {
          setIsLaunching(false);
        }
      }
    })();

    return () => {
      mounted = false;

      // Ignore pending catalogue responses
      // after the shell is unmounted.
      foodsRequest.current += 1;
    };
  }, [
    applySession,
    applyApiConfiguration,
  ]);

  /**
   * Existing session revalidation.
   *
   * Revalidate signed-in sessions when returning
   * to the app and near token expiry.
   */
  useEffect(() => {
    if (isLaunching || !authSession) {
      return undefined;
    }

    let active = true;

    async function check() {
      if (
        profileCheckBusy.current ||
        authBusy.current ||
        !sessionRef.current
      ) {
        return;
      }

      profileCheckBusy.current = true;

      const currentRevision = revision.current;

      try {
        const result = await getCurrentUser({
          baseUrl: apiBaseUrl,
        });

        if (
          !active ||
          currentRevision !== revision.current
        ) {
          return;
        }

        if (result.ok) {
          applySession(result.session);
        } else if (
          [401, 403].includes(result.status)
        ) {
          applySession(null);
        } else if (
          sessionRef.current &&
          Date.now() >= sessionRef.current.expiresAt
        ) {
          // A transient network error does not
          // revoke a valid cached session.
          applySession(null);
        }
      } finally {
        profileCheckBusy.current = false;
      }
    }

    const subscription = AppState.addEventListener(
      'change',
      (state) => {
        if (state === 'active') {
          check();
        }
      }
    );

    const timer = setInterval(() => {
      if (
        AppState.currentState === 'active' &&
        sessionRef.current &&
        Date.now() >=
        sessionRef.current.expiresAt - 60000
      ) {
        check();
      }
    }, 30000);

    return () => {
      active = false;

      subscription.remove();

      clearInterval(timer);
    };
  }, [
    isLaunching,
    apiBaseUrl,
    Boolean(authSession),
    applySession,
  ]);

  /**
   * Existing authentication success handler.
   */
  const handleAuthSuccess = useCallback(
    (session) => {
      revision.current += 1;

      // auth.js already saved both tokens securely.
      applySession(session);
    },
    [applySession]
  );

  /**
   * Existing sign-out handler.
   */
  const handleSignOut = useCallback(
    async () => {
      if (authBusy.current) {
        return;
      }

      authBusy.current = true;

      revision.current += 1;

      try {
        const result = await signOutUser();

        if (!result.ok) {
          Alert.alert(
            'Sign-out failed',
            result.error
          );

          return;
        }

        applySession(null);

        if (result.warning) {
          Alert.alert(
            'Signed out locally',
            result.warning
          );
        }
      } finally {
        authBusy.current = false;
      }
    },
    [applySession]
  );

  /**
   * Save API settings.
   *
   * Preserve the existing backend-change
   * authentication safety behaviour.
   */
  const handleSaveApiSettings = async (
    nextSettings
  ) => {
    if (authBusy.current) {
      throw new Error(
        'Authentication is busy. Please retry.'
      );
    }

    authBusy.current = true;

    try {
      const clean = await saveApiSettings(
        nextSettings
      );

      const backendChanged =
        normalizeBaseUrl(clean.baseUrl) !==
        normalizeBaseUrl(apiBaseUrl);

      if (backendChanged) {
        revision.current += 1;

        // Preserve existing session revocation
        // when changing backend configuration.
        const result = await signOutUser();

        applySession(null);

        if (!result.ok || result.warning) {
          Alert.alert(
            'Backend changed',
            result.error || result.warning
          );
        }
      }

      // Invalidate the old catalogue and start
      // loading the new configuration.
      applyApiConfiguration(
        clean.useDemoMode,
        clean.baseUrl
      );

      return clean;
    } finally {
      authBusy.current = false;
    }
  };

  /**
   * Derive safe screen state.
   *
   * Even during a configuration transition,
   * only expose data matching the active mode
   * and backend URL.
   */
  const activeCatalogueKey = getCatalogueKey(
    isDemoMode,
    apiBaseUrl
  );

  const catalogueMatchesConfiguration =
    catalogue.key === activeCatalogueKey;

  const foodsLoading =
    !catalogueMatchesConfiguration ||
    catalogue.loading;

  const foodsError =
    catalogueMatchesConfiguration
      ? catalogue.error
      : null;

  const foods =
    catalogueMatchesConfiguration &&
      !foodsLoading &&
      !foodsError
      ? catalogue.foods
      : [];

  /**
   * Application launch screen.
   */
  if (isLaunching) {
    return (
      <View
        style={[
          styles.launchScreen,
          {
            backgroundColor: theme.background,
          },
        ]}
      >
        <StatusBar
          style={theme.statusBarStyle}
        />

        <FadeView
          triggerKey="launch"
          style={styles.launchCenter}
        >
          <BotanicalLoader size="lg" />

          <Text
            style={[
              styles.launchTitle,
              {
                color: theme.heading,
              },
            ]}
          >
            NutriGoa
          </Text>

          <Text
            style={[
              styles.launchSub,
              {
                color: theme.textMuted,
              },
            ]}
          >
            Everyday &amp; Goan nutrition per 100 g
          </Text>
        </FadeView>
      </View>
    );
  }

  /**
   * Main application.
   */
  return (
    <NutriGoaContent
      isDemoMode={isDemoMode}
      apiBaseUrl={apiBaseUrl}
      authSession={authSession}
      onAuthSuccess={handleAuthSuccess}
      onSignOut={handleSignOut}
      onSaveApiSettings={
        handleSaveApiSettings
      }
      foods={foods}
      foodsLoading={foodsLoading}
      foodsError={foodsError}
      refreshFoods={refreshFoods}
    />
  );
}

/**
 * Root application component.
 */
export default function App() {
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <NutriGoaShell />
      </ThemeProvider>
    </SafeAreaProvider>
  );
}

// Application Styles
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
