import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { AccessibilityInfo, useColorScheme } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { DARK_THEME, LIGHT_THEME } from './colors';

const THEME_STORAGE_KEY = '@nutrigoa/theme_preference';
const MOTION_STORAGE_KEY = '@nutrigoa/reduce_motion_preference';

const ThemeContext = createContext(null);

/**
 * Provides Light/Dark theme state (supporting system, light, dark)
 * and minimal-motion preference across the app.
 */
export function ThemeProvider({ children }) {
  const systemScheme = useColorScheme();
  const [themePreference, setThemePreferenceState] = useState('system');
  const [systemReduceMotion, setSystemReduceMotion] = useState(false);
  const [userReduceMotion, setUserReduceMotionState] = useState(false);

  useEffect(() => {
    let mounted = true;

    AsyncStorage.getItem(THEME_STORAGE_KEY)
      .then((saved) => {
        if (mounted && (saved === 'light' || saved === 'dark' || saved === 'system')) {
          setThemePreferenceState(saved);
        }
      })
      .catch(() => {});

    AsyncStorage.getItem(MOTION_STORAGE_KEY)
      .then((saved) => {
        if (mounted && (saved === 'true' || saved === 'false')) {
          setUserReduceMotionState(saved === 'true');
        }
      })
      .catch(() => {});

    AccessibilityInfo.isReduceMotionEnabled()
      .then((enabled) => {
        if (mounted) {
          setSystemReduceMotion(Boolean(enabled));
        }
      })
      .catch(() => {});

    const subscription = AccessibilityInfo.addEventListener?.(
      'reduceMotionChanged',
      (enabled) => {
        setSystemReduceMotion(Boolean(enabled));
      }
    );

    return () => {
      mounted = false;
      subscription?.remove?.();
    };
  }, []);

  const setThemePreference = (nextPref) => {
    setThemePreferenceState(nextPref);
    AsyncStorage.setItem(THEME_STORAGE_KEY, nextPref).catch(() => {});
  };

  const toggleTheme = () => {
    const currentlyDark =
      themePreference === 'dark' ||
      (themePreference === 'system' && systemScheme === 'dark');
    setThemePreference(currentlyDark ? 'light' : 'dark');
  };

  const setUserReduceMotion = (enabled) => {
    setUserReduceMotionState(Boolean(enabled));
    AsyncStorage.setItem(MOTION_STORAGE_KEY, String(Boolean(enabled))).catch(() => {});
  };

  const resolvedMode =
    themePreference === 'system'
      ? systemScheme === 'dark'
        ? 'dark'
        : 'light'
      : themePreference;

  const theme = resolvedMode === 'dark' ? DARK_THEME : LIGHT_THEME;
  const reduceMotion = systemReduceMotion || userReduceMotion;

  const value = useMemo(
    () => ({
      theme,
      themePreference,
      setThemePreference,
      toggleTheme,
      resolvedMode,
      reduceMotion,
      userReduceMotion,
      setUserReduceMotion,
    }),
    [theme, themePreference, resolvedMode, reduceMotion, userReduceMotion]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error('useTheme must be used inside ThemeProvider');
  }
  return ctx;
}
