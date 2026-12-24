import React from 'react';
import Svg, { Circle, Ellipse, Path, Rect } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';

/**
 * Custom botanical-inspired SVG dish illustrations for the 8 supported foods.
 * Keeps visual hierarchy clean without relying on inconsistent system emojis.
 */
export function FoodIllustration({ foodId, size = 64 }) {
  const { theme } = useTheme();
  const plateOuter = theme.isDark ? '#27352D' : '#D7F2E3';
  const plateInner = theme.isDark ? '#1E2A23' : '#FFFFFF';

  const renderDish = () => {
    switch (foodId) {
      case 'FOOD001': // Poha
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#95D9A7" />
            <Circle cx="31" cy="31" r="4" fill="#134C32" />
            <Circle cx="42" cy="33" r="3" fill="#78C894" />
            <Circle cx="36" cy="42" r="3.2" fill="#389664" />
            <Path
              d="M24 38c4-5 11-5 15 0"
              stroke="#49744C"
              strokeWidth="2.5"
              strokeLinecap="round"
              fill="none"
            />
          </>
        );
      case 'FOOD002': // Upma
        return (
          <>
            <Circle cx="36" cy="36" r="21" fill="#95D9A7" />
            <Circle cx="36" cy="36" r="14" fill="#D7F2E3" />
            <Circle cx="31" cy="34" r="2.6" fill="#134C32" />
            <Circle cx="41" cy="39" r="2.6" fill="#78C894" />
            <Circle cx="39" cy="29" r="2.2" fill="#6F935D" />
          </>
        );
      case 'FOOD003': // Idli
        return (
          <>
            <Circle cx="30" cy="39" r="11" fill="#FFFFFF" stroke="#D7F2E3" strokeWidth="1.5" />
            <Circle cx="43" cy="34" r="10.5" fill="#FFFFFF" stroke="#D7F2E3" strokeWidth="1.5" />
            <Circle cx="44" cy="46" r="6" fill="#78C894" />
          </>
        );
      case 'FOOD004': // Dosa
        return (
          <>
            <Path
              d="M17 44 L54 24 L49 48 Z"
              fill="#389664"
              stroke="#389664"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
            <Circle cx="26" cy="28" r="5" fill="#CDF4D0" />
            <Circle cx="51" cy="45" r="5" fill="#78C894" />
          </>
        );
      case 'FOOD005': // Rice
        return (
          <>
            <Circle cx="36" cy="36" r="21" fill="#FFFFFF" stroke="#D7F2E3" strokeWidth="1.5" />
            <Ellipse cx="32" cy="33" rx="3" ry="1.4" fill="#D9D3C4" />
            <Ellipse cx="40" cy="38" rx="3" ry="1.4" fill="#D9D3C4" />
            <Ellipse cx="35" cy="42" rx="3" ry="1.4" fill="#D9D3C4" />
            <Path d="M35 28c2-3 6-3 7 0" stroke="#134C32" strokeWidth="2.4" strokeLinecap="round" fill="none" />
          </>
        );
      case 'FOOD006': // Chapati
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#95D9A7" />
            <Circle cx="31" cy="31" r="2.6" fill="#389664" />
            <Circle cx="42" cy="34" r="3" fill="#389664" />
            <Circle cx="35" cy="43" r="2.4" fill="#389664" />
            <Circle cx="40" cy="40" r="2" fill="#14633C" />
          </>
        );
      case 'FOOD007': // Goan Fish Curry
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#78C894" />
            <Circle cx="36" cy="36" r="18" fill="#14633C" />
            <Ellipse cx="35" cy="36" rx="9" ry="6" fill="#FFFFFF" />
            <Circle cx="27" cy="28" r="2.4" fill="#134C32" />
            <Circle cx="44" cy="43" r="2.4" fill="#134C32" />
          </>
        );
      case 'FOOD008': // Sol Kadhi
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#D7F2E3" />
            <Circle cx="36" cy="36" r="18" fill="#389664" />
            <Path
              d="M28 33c3-4 8-4 11 0"
              stroke="#134C32"
              strokeWidth="2.5"
              strokeLinecap="round"
              fill="none"
            />
            <Circle cx="42" cy="41" r="2.5" fill="#134C32" />
          </>
        );
      default:
        return (
          <>
            <Circle cx="36" cy="36" r="19" fill="#CDF4D0" />
            <Rect x="28" y="34" width="16" height="4" rx="2" fill="#134C32" />
          </>
        );
    }
  };

  return (
    <Svg width={size} height={size} viewBox="0 0 72 72">
      <Circle cx="36" cy="36" r="34" fill={plateOuter} />
      <Circle cx="36" cy="36" r="28" fill={plateInner} />
      {renderDish()}
    </Svg>
  );
}
