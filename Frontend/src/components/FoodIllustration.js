import React from 'react';
import Svg, { Circle, Ellipse, Path, Rect } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';

/**
 * Custom botanical-inspired SVG dish illustrations for the 8 supported foods.
 * Keeps visual hierarchy clean without relying on inconsistent system emojis.
 */
export function FoodIllustration({ foodId, size = 64 }) {
  const { theme } = useTheme();
  const plateOuter = theme.isDark ? '#27352D' : '#EFE7D6';
  const plateInner = theme.isDark ? '#1E2A23' : '#FFFDF8';

  const renderDish = () => {
    switch (foodId) {
      case 'FOOD001': // Poha
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#E9B84A" />
            <Circle cx="31" cy="31" r="4" fill="#245C45" />
            <Circle cx="42" cy="33" r="3" fill="#D98268" />
            <Circle cx="36" cy="42" r="3.2" fill="#C97F43" />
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
            <Circle cx="36" cy="36" r="21" fill="#E8D8B5" />
            <Circle cx="36" cy="36" r="14" fill="#F3E7CC" />
            <Circle cx="31" cy="34" r="2.6" fill="#245C45" />
            <Circle cx="41" cy="39" r="2.6" fill="#D98268" />
            <Circle cx="39" cy="29" r="2.2" fill="#6F935D" />
          </>
        );
      case 'FOOD003': // Idli
        return (
          <>
            <Circle cx="30" cy="39" r="11" fill="#F7F3E9" stroke="#DDD4C1" strokeWidth="1.5" />
            <Circle cx="43" cy="34" r="10.5" fill="#FFFDF8" stroke="#DDD4C1" strokeWidth="1.5" />
            <Circle cx="44" cy="46" r="6" fill="#D98268" />
          </>
        );
      case 'FOOD004': // Dosa
        return (
          <>
            <Path
              d="M17 44 L54 24 L49 48 Z"
              fill="#D99B4E"
              stroke="#BA7C32"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
            <Circle cx="26" cy="28" r="5" fill="#DDE9DF" />
            <Circle cx="51" cy="45" r="5" fill="#D98268" />
          </>
        );
      case 'FOOD005': // Rice
        return (
          <>
            <Circle cx="36" cy="36" r="21" fill="#F8F5EC" stroke="#E0DACB" strokeWidth="1.5" />
            <Ellipse cx="32" cy="33" rx="3" ry="1.4" fill="#D9D3C4" />
            <Ellipse cx="40" cy="38" rx="3" ry="1.4" fill="#D9D3C4" />
            <Ellipse cx="35" cy="42" rx="3" ry="1.4" fill="#D9D3C4" />
            <Path d="M35 28c2-3 6-3 7 0" stroke="#245C45" strokeWidth="2.4" strokeLinecap="round" fill="none" />
          </>
        );
      case 'FOOD006': // Chapati
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#D8AE78" />
            <Circle cx="31" cy="31" r="2.6" fill="#A67443" />
            <Circle cx="42" cy="34" r="3" fill="#A67443" />
            <Circle cx="35" cy="43" r="2.4" fill="#A67443" />
            <Circle cx="40" cy="40" r="2" fill="#946233" />
          </>
        );
      case 'FOOD007': // Goan Fish Curry
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#D98268" />
            <Circle cx="36" cy="36" r="18" fill="#C96449" />
            <Ellipse cx="35" cy="36" rx="9" ry="6" fill="#FAF7F0" />
            <Circle cx="27" cy="28" r="2.4" fill="#245C45" />
            <Circle cx="44" cy="43" r="2.4" fill="#245C45" />
          </>
        );
      case 'FOOD008': // Sol Kadhi
        return (
          <>
            <Circle cx="36" cy="36" r="22" fill="#EAB5AC" />
            <Circle cx="36" cy="36" r="18" fill="#DF958B" />
            <Path
              d="M28 33c3-4 8-4 11 0"
              stroke="#245C45"
              strokeWidth="2.5"
              strokeLinecap="round"
              fill="none"
            />
            <Circle cx="42" cy="41" r="2.5" fill="#245C45" />
          </>
        );
      default:
        return (
          <>
            <Circle cx="36" cy="36" r="19" fill="#DDE9DF" />
            <Rect x="28" y="34" width="16" height="4" rx="2" fill="#245C45" />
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
