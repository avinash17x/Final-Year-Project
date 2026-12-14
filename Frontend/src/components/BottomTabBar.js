import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Camera, Home, Info, UtensilsCrossed } from 'lucide-react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useTheme } from '../theme/ThemeContext';
import { FONT_SANS, RADII } from '../theme/typography';
import { MinimalPressable } from './Motion';

const TABS = [
  { key: 'home', label: 'Home', Icon: Home },
  { key: 'scan', label: 'Scan', Icon: Camera },
  { key: 'foods', label: 'Foods', Icon: UtensilsCrossed },
  { key: 'profile', label: 'Profile', Icon: Info },
];

export function BottomTabBar({ activeTab, onSelectTab }) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();

  return (
    <View
      style={[
        styles.container,
        {
          backgroundColor: theme.tabBar,
          borderTopColor: theme.border,
          paddingBottom: Math.max(insets.bottom, 10),
        },
      ]}
    >
      {TABS.map(({ key, label, Icon }) => {
        const active = activeTab === key;
        const iconColor = active
          ? theme.isDark
            ? theme.softSage
            : theme.primary
          : theme.textMuted;
        const labelColor = active
          ? theme.isDark
            ? theme.softSage
            : theme.primary
          : theme.textMuted;

        return (
          <MinimalPressable
            key={key}
            onPress={() => onSelectTab(key)}
            accessibilityLabel={`${label} tab`}
            accessibilityRole="tab"
            style={styles.tabItem}
          >
            <View
              style={[
                styles.pill,
                active && {
                  backgroundColor: theme.surfaceSecondary,
                },
              ]}
            >
              <Icon size={19} color={iconColor} strokeWidth={active ? 2.2 : 1.8} />
            </View>
            <Text
              style={[
                styles.label,
                { color: labelColor, fontWeight: active ? '700' : '500' },
              ]}
            >
              {label}
            </Text>
          </MinimalPressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    borderTopWidth: 1,
    paddingTop: 8,
    paddingHorizontal: 10,
  },
  tabItem: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 48,
    gap: 3,
  },
  pill: {
    paddingHorizontal: 14,
    paddingVertical: 5,
    borderRadius: RADII.pill,
  },
  label: {
    fontFamily: FONT_SANS,
    fontSize: 11,
  },
});
