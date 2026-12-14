import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Pressable } from 'react-native';
import { useTheme } from '../theme/ThemeContext';

const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

/**
 * Subtle fade-in container (160ms, opacity only).
 * Automatically skips animation when reduced motion is enabled.
 */
export function FadeView({ children, style, triggerKey, duration = 160 }) {
  const { reduceMotion } = useTheme();
  const opacity = useRef(new Animated.Value(reduceMotion ? 1 : 0)).current;

  useEffect(() => {
    if (reduceMotion) {
      opacity.setValue(1);
      return;
    }
    opacity.setValue(0);
    const anim = Animated.timing(opacity, {
      toValue: 1,
      duration,
      easing: Easing.out(Easing.quad),
      useNativeDriver: true,
    });
    anim.start();
    return () => anim.stop();
  }, [triggerKey, reduceMotion, duration, opacity]);

  return <Animated.View style={[{ opacity }, style]}>{children}</Animated.View>;
}

/**
 * Subtle press feedback wrapper (micro 0.985 scale, 90ms).
 * Uses AnimatedPressable with plain array styles for cross-platform safety.
 */
export function MinimalPressable({
  children,
  onPress,
  disabled,
  style,
  accessibilityLabel,
  accessibilityRole = 'button',
  hitSlop,
  scaleTo = 0.985,
}) {
  const { reduceMotion } = useTheme();
  const scale = useRef(new Animated.Value(1)).current;
  const [pressed, setPressed] = useState(false);

  const animateTo = (value) => {
    if (reduceMotion) return;
    Animated.timing(scale, {
      toValue: value,
      duration: 90,
      easing: Easing.out(Easing.quad),
      useNativeDriver: true,
    }).start();
  };

  return (
    <AnimatedPressable
      onPress={onPress}
      disabled={disabled}
      hitSlop={hitSlop}
      accessibilityLabel={accessibilityLabel}
      accessibilityRole={accessibilityRole}
      onPressIn={() => {
        setPressed(true);
        animateTo(scaleTo);
      }}
      onPressOut={() => {
        setPressed(false);
        animateTo(1);
      }}
      style={[
        style,
        !reduceMotion ? { transform: [{ scale }] } : null,
        reduceMotion && pressed && !disabled ? { opacity: 0.85 } : null,
      ]}
    >
      {children}
    </AnimatedPressable>
  );
}
