import React, { useEffect, useRef } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS } from '../theme/typography';

const SIZE_MAP = {
  sm: 48,
  md: 68,
  lg: 88,
};

/**
 * Minimal botanical loading animation built with the NutriGoa palette:
 * - Smooth rotating dual-arc ring (Deep leafy green + Muted coral)
 * - Gentle breathing leaf center
 * - Respects reduced-motion accessibility & app preference
 */
export function BotanicalLoader({
  size = 'md',
  label,
  tone = 'surface', // 'surface' | 'overlay'
}) {
  const { theme, reduceMotion } = useTheme();
  const dim = typeof size === 'number' ? size : SIZE_MAP[size] || SIZE_MAP.md;

  const spin = useRef(new Animated.Value(0)).current;
  const breath = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (reduceMotion) {
      spin.setValue(0);
      breath.setValue(0);
      return;
    }

    const spinAnim = Animated.loop(
      Animated.timing(spin, {
        toValue: 1,
        duration: 1500,
        easing: Easing.linear,
        useNativeDriver: true,
      })
    );

    const breathAnim = Animated.loop(
      Animated.sequence([
        Animated.timing(breath, {
          toValue: 1,
          duration: 900,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: true,
        }),
        Animated.timing(breath, {
          toValue: 0,
          duration: 900,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: true,
        }),
      ])
    );

    spinAnim.start();
    breathAnim.start();

    return () => {
      spinAnim.stop();
      breathAnim.stop();
    };
  }, [reduceMotion, spin, breath]);

  const rotate = spin.interpolate({
    inputRange: [0, 1],
    outputRange: ['0deg', '360deg'],
  });

  const leafScale = breath.interpolate({
    inputRange: [0, 1],
    outputRange: [0.95, 1.05],
  });

  const leafOpacity = breath.interpolate({
    inputRange: [0, 1],
    outputRange: [0.85, 1],
  });

  const isOverlay = tone === 'overlay';
  const trackColor = isOverlay
    ? 'rgba(221, 233, 223, 0.28)'
    : theme.isDark
      ? '#26382E'
      : '#DDE9DF';
  const primaryArc = isOverlay
    ? '#FAF7F0'
    : theme.isDark
      ? '#5AA07E'
      : '#245C45';
  const coralArc = '#D98268';
  const coreBg = isOverlay
    ? '#245C45'
    : theme.isDark
      ? '#203128'
      : '#245C45';
  const leafColor = '#DDE9DF';
  const textColor = isOverlay ? '#FAF7F0' : theme.textSecondary;

  return (
    <View
      style={styles.wrap}
      accessibilityRole="progressbar"
      accessibilityLabel={label || 'Loading'}
    >
      <View style={[styles.ringContainer, { width: dim, height: dim }]}>
        {/* Rotating dual-arc ring */}
        <Animated.View
          style={[
            StyleSheet.absoluteFill,
            !reduceMotion ? { transform: [{ rotate }] } : null,
          ]}
        >
          <Svg width={dim} height={dim} viewBox="0 0 64 64">
            <Circle
              cx="32"
              cy="32"
              r="27"
              fill="none"
              stroke={trackColor}
              strokeWidth="3.5"
            />
            <Circle
              cx="32"
              cy="32"
              r="27"
              fill="none"
              stroke={primaryArc}
              strokeWidth="3.8"
              strokeLinecap="round"
              strokeDasharray="62 108"
            />
            <Circle
              cx="32"
              cy="32"
              r="27"
              fill="none"
              stroke={coralArc}
              strokeWidth="3.8"
              strokeLinecap="round"
              strokeDasharray="20 150"
              strokeDashoffset="-86"
            />
          </Svg>
        </Animated.View>

        {/* Breathing botanical leaf core */}
        <Animated.View
          style={[
            styles.core,
            {
              width: dim * 0.6,
              height: dim * 0.6,
              borderRadius: (dim * 0.6) / 2,
              backgroundColor: coreBg,
            },
            !reduceMotion
              ? {
                  opacity: leafOpacity,
                  transform: [{ scale: leafScale }],
                }
              : null,
          ]}
        >
          <Svg width={dim * 0.36} height={dim * 0.36} viewBox="0 0 24 24">
            <Path
              d="M5 15c7-11 15-8 14-8-1 8-6 13-14 8Z"
              fill={leafColor}
            />
            <Path
              d="M7 14c3.5-3 7-4.5 9.5-5.5"
              stroke={coreBg}
              strokeWidth="1.5"
              strokeLinecap="round"
              fill="none"
            />
          </Svg>
        </Animated.View>
      </View>

      {label ? (
        <Text style={[styles.label, { color: textColor }]}>{label}</Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    alignItems: 'center',
    justifyContent: 'center',
    gap: 12,
  },
  ringContainer: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  core: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  label: {
    fontFamily: FONT_SANS,
    fontSize: 13.5,
    fontWeight: '600',
    textAlign: 'center',
  },
});
