import React, {
  createContext,
  useContext,
  useRef,
  useState,
  useEffect,
  useMemo,
} from 'react';

import {
  Animated,
  Keyboard,
  Platform,
  StyleSheet,
  TextInput,
} from 'react-native';

import { useTheme } from '../theme/ThemeContext';

const Motion = createContext(null);
const Focus = createContext(null);

export function ScrollSurface({
  keyboardAware,
  children,
  ...props
}) {
  const { reduceMotion } = useTheme();

  const scroll = useRef(null);
  const field = useRef(null);
  const offset = useRef(0);
  const revision = useRef(0);

  const [y] = useState(() => new Animated.Value(0));

  const [height, setHeight] = useState(0);
  const [content, setContent] = useState(0);
  const [extra, setExtra] = useState(0);
  const [typing, setTyping] = useState(false);

  const disabled = useRef(reduceMotion);

  useEffect(() => {
    disabled.current = reduceMotion;
  }, [reduceMotion]);

  // Keep the focused input above the keyboard.

  const focus = useMemo(() => {
    function adjust() {
      if (!keyboardAware) return;

      const id = ++revision.current;

      requestAnimationFrame(() => {
        if (id !== revision.current) return;

        const node =
          scroll.current?.getNativeScrollRef?.()
          ?? scroll.current;

        node?.measureInWindow((x, top, w, h) => {
          if (!h || id !== revision.current) return;

          const bottom = Math.min(
            top + h,
            Keyboard.metrics()?.screenY ?? Infinity
          );

          if (Platform.OS === 'android') {
            setExtra(Math.max(0, top + h - bottom));
          }

          field.current?.measureInWindow(
            (left, t, width, size) => {
              if (
                id !== revision.current ||
                !size ||
                !field.current?.isFocused()
              ) {
                return;
              }

              const delta =
                t < top + 16
                  ? t - top - 16
                  : Math.max(0, t + size + 16 - bottom);

              if (Math.abs(delta) > 1) {
                scroll.current?.scrollTo({
                  y: Math.max(0, offset.current + delta),
                  animated: !disabled.current,
                });
              }
            }
          );
        });
      });
    }

    return {
      adjust,

      cancel() {
        revision.current++;
      },

      enter(node) {
        field.current = node;
        setTyping(true);
        adjust();
      },

      leave(node) {
        if (field.current !== node) return;

        revision.current++;
        field.current = null;
        setTyping(false);
      },
    };
  }, [keyboardAware]);

  // Keyboard visibility and cleanup.

  useEffect(() => {
    if (!keyboardAware) return;

    const show = Keyboard.addListener(
      'keyboardDidShow',
      focus.adjust
    );

    const hide = Keyboard.addListener(
      'keyboardDidHide',
      () => {
        focus.cancel();
        setExtra(0);
      }
    );

    return () => {
      show.remove();
      hide.remove();
      focus.cancel();
    };
  }, [focus, keyboardAware]);

  useEffect(() => {
    if (extra) focus.adjust();
  }, [extra, focus]);

  // Native scroll tracking without per-frame state updates.

  const track = useMemo(
    () =>
      Animated.event(
        [{ nativeEvent: { contentOffset: { y } } }],
        {
          useNativeDriver: Platform.OS !== 'web',
          listener: !keyboardAware ? undefined : event => {
            offset.current =
              event.nativeEvent.contentOffset.y;
          },
        }
      ),
    [y, keyboardAware]
  );

  const style =
    StyleSheet.flatten(props.contentContainerStyle) || {};

  const top =
    style.paddingTop ??
    style.paddingVertical ??
    style.padding ??
    0;

  const pad =
    style.paddingBottom ??
    style.paddingVertical ??
    style.padding ??
    0;


  const active = !reduceMotion && !typing;




  const motion = useMemo(
    () => active ? { y, height, content, top } : null,
    [active, y, height, content, top]
  );

  return (
    <Focus.Provider value={focus}>
      <Motion.Provider value={motion}>
        <Animated.ScrollView
          {...props}
          ref={scroll}
          contentContainerStyle={
            extra
              ? [style, { paddingBottom: pad + extra }]
              : style
          }
          keyboardDismissMode="none"
          keyboardShouldPersistTaps="handled"
          decelerationRate={
            active && Platform.OS === 'android'
              ? 0.992
              : 'normal'
          }
          onScroll={track}
          scrollEventThrottle={16}
          onScrollBeginDrag={focus.cancel}
          onLayout={event => {
            setHeight(event.nativeEvent.layout.height);
            focus.adjust();
          }}
          onContentSizeChange={(width, h) => {
            setContent(h);
          }}
        >
          {children}
        </Animated.ScrollView>
      </Motion.Provider>
    </Focus.Provider>
  );
}

// Keyboard-aware text input.

export function ScrollInput({
  onFocus,
  onBlur,
  ...props
}) {
  const focus = useContext(Focus);
  const ref = useRef(null);

  useEffect(() => {
    const node = ref.current;

    return () => focus?.leave(node);
  }, [focus]);

  return (
    <TextInput
      {...props}
      ref={ref}
      onFocus={event => {
        focus?.enter(ref.current);
        onFocus?.(event);
      }}
      onBlur={event => {
        focus?.leave(ref.current);
        onBlur?.(event);
      }}
    />
  );
}

// Scroll-triggered section reveals and hero parallax.

export function ScrollSection({
  hero,
  origin = 0,
  style,
  ...props
}) {
  const motion = useContext(Motion);

  const [position, setPosition] = useState(null);


  const [entry] = useState(
    () => new Animated.Value(motion ? 0 : 1)
  );

  const enabled = !!motion;

  // Entrance animation

  useEffect(() => {
    if (!enabled) {
      entry.setValue(1);
      return;
    }

    const animation = Animated.timing(entry, {
      toValue: 1,
      duration: 480,
      useNativeDriver: Platform.OS !== 'web',
      isInteraction: false,
    });

    animation.start();

    return () => animation.stop();
  }, [enabled, entry]);

  // Scroll-linked animations

  const effect = useMemo(() => {
    if (!motion) return null;

    const {
      y,
      height,
      content,
      top
    } = motion;

    const intro = entry.interpolate({
      inputRange: [0, 1],
      outputRange: [24, 0],
    });

    const base = {
      opacity: entry,
      transform: [
        { translateY: intro }
      ]
    };

    if (
      !height ||
      content <= height ||
      position === null ||
      origin === null
    ) {
      return base;
    }

    const limit = content - height;

    const start = Math.max(
      0,
      position + origin + top - height + 12
    );

    const end = Math.min(
      limit,
      start + Math.min(240, height * 0.36)
    );

    if (
      !hero &&
      (start === 0 || end - start < 12)
    ) {
      return base;
    }


    const from = hero ? 0 : start;

    const to = hero
      ? Math.min(220, limit)
      : end;

    const span = to - from;

    // Smooth opacity transition

    const fade = y.interpolate({
      inputRange: [from, to],
      outputRange: hero
        ? [1, 0.84]
        : [0.25, 1],
      extrapolate: 'clamp',
    });

    // Restrained movement to reduce visual jitter

    const travel = hero
      ? -11
      : Math.min(22, span * 0.12);

    // Eased scroll-linked movement

    const shift = y.interpolate({
      inputRange: [
        from,
        from + span * 0.25,
        from + span * 0.75,
        to,
      ],

      outputRange: hero
        ? [
            0,
            travel * 0.15,
            travel * 0.85,
            travel,
          ]
        : [
            travel,
            travel * 0.85,
            travel * 0.15,
            0,
          ],

      extrapolate: 'clamp',
    });

    return {
      opacity: Animated.multiply(
        entry,
        fade
      ),

      transform: [
        {
          translateY: Animated.add(
            intro,
            shift
          ),
        },
      ],
    };

  }, [entry, motion, position, origin, hero]);

  return (
    <Animated.View
      {...props}
      style={[style, effect]}
      onLayout={event => {
        setPosition(event.nativeEvent.layout.y);
      }}
    />
  );
}
