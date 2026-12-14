import React, { useEffect, useState } from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';
import { LogIn } from 'lucide-react-native';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, FONT_SERIF, RADII } from '../theme/typography';
import { MinimalPressable } from './Motion';

/**
 * Displays the signed-in user's profile picture (or initial fallback)
 * in the top header, or a compact Sign In pill when logged out.
 */
export function AccountAvatar({
  user,
  size = 40,
  onPress,
  showSignInPill = false,
}) {
  const { theme } = useTheme();
  const [imgFailed, setImgFailed] = useState(false);

  useEffect(() => {
    setImgFailed(false);
  }, [user?.avatar_url]);

  if (!user) {
    if (!showSignInPill) {
      return null;
    }
    return (
      <MinimalPressable
        onPress={onPress}
        accessibilityLabel="Sign in or sign up"
        style={[
          styles.signInPill,
          {
            backgroundColor: theme.surfaceSecondary,
            borderColor: theme.border,
            height: size,
          },
        ]}
      >
        <LogIn size={14} color={theme.heading} />
        <Text style={[styles.signInPillText, { color: theme.heading }]}>
          Sign In
        </Text>
      </MinimalPressable>
    );
  }

  const initial = (user.full_name || user.email || 'U')
    .trim()
    .charAt(0)
    .toUpperCase();
  const showImage = Boolean(user.avatar_url) && !imgFailed;

  const content = showImage ? (
    <Image
      source={{ uri: user.avatar_url }}
      onError={() => setImgFailed(true)}
      style={{
        width: size - 4,
        height: size - 4,
        borderRadius: (size - 4) / 2,
      }}
      accessibilityLabel={`${user.full_name || 'User'} profile picture`}
    />
  ) : (
    <Text
      style={[
        styles.initialText,
        {
          color: theme.accentText,
          fontSize: Math.round(size * 0.42),
        },
      ]}
    >
      {initial}
    </Text>
  );

  const frameStyle = [
    styles.avatarFrame,
    {
      width: size,
      height: size,
      borderRadius: size / 2,
      backgroundColor: theme.accentSoft,
      borderColor: theme.accent,
    },
  ];

  if (!onPress) {
    return <View style={frameStyle}>{content}</View>;
  }

  return (
    <MinimalPressable
      onPress={onPress}
      accessibilityLabel={`Account profile for ${user.full_name || user.email}`}
      style={frameStyle}
    >
      {content}
    </MinimalPressable>
  );
}

const styles = StyleSheet.create({
  avatarFrame: {
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  initialText: {
    fontFamily: FONT_SERIF,
    fontWeight: '700',
  },
  signInPill: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 13,
    borderRadius: RADII.pill,
    borderWidth: 1,
    gap: 6,
  },
  signInPillText: {
    fontFamily: FONT_SANS,
    fontSize: 13,
    fontWeight: '700',
  },
});
