import { webLightTheme, type Theme } from '@fluentui/react-components';

/** The approved colors, from docs/design/design.md. */
export const color = {
  ink: '#111114',
  gray: '#6B6F76',
  hairline: '#ECECEE',
  soft: '#F6F6F7',
  white: '#FFFFFF',
  blue: '#3B5BFD',
  blueHover: '#2A45D6', // link hover, from the approved markup
  outline: '#D4D4D8',
  // The urgency chip, for Destroyed and Unlivable.
  urgencyText: '#92400E',
  urgencyFill: '#FEF3C7',
  // Status dots only, always next to a word.
  green: '#12A150',
  amber: '#F5A524',
  red: '#E5484D',
} as const;

const font = "'DM Sans', system-ui, sans-serif";

/** Phone width, from docs/design/design.md. */
export const PHONE = '@media (max-width: 600px)';

/** Fluent's theme, changed so nothing looks like stock Fluent. docs/design/design.md wins. */
export const theme: Theme = {
  ...webLightTheme,
  fontFamilyBase: font,
  fontFamilyNumeric: font,
  colorNeutralForeground1: color.ink,
  colorNeutralForeground1Hover: color.ink,
  colorNeutralForeground1Pressed: color.ink,
  colorNeutralForeground2: color.ink,
  colorNeutralForeground2Hover: color.ink,
  colorNeutralForeground2Pressed: color.ink,
  colorNeutralForeground3: color.gray,
  colorNeutralBackground1: color.white,
  colorNeutralBackground1Hover: color.soft,
  colorNeutralBackground1Pressed: color.hairline,
  colorNeutralStroke1: color.outline,
  colorNeutralStroke2: color.hairline,
  colorBrandBackground: color.ink,
  colorBrandBackgroundHover: color.ink,
  colorBrandBackgroundPressed: color.ink,
  colorBrandForeground1: color.ink,
  colorBrandForeground2: color.ink,
  colorBrandStroke1: color.ink,
  colorCompoundBrandBackground: color.ink,
  colorCompoundBrandForeground1: color.ink,
  colorCompoundBrandStroke: color.ink,
  colorBrandForegroundLink: color.blue,
  colorBrandForegroundLinkHover: color.blueHover,
  colorBrandForegroundLinkPressed: color.blueHover,
  colorStrokeFocus2: color.ink,
  colorNeutralStencil1: color.soft,
  colorNeutralStencil2: color.hairline,
  shadow2: 'none',
  shadow4: 'none',
  shadow8: 'none',
  shadow16: 'none',
  shadow28: 'none',
  shadow64: 'none',
};
