import { createCustomFocusIndicatorStyle, makeStyles, shorthands } from '@fluentui/react-components';
import { color } from './theme';

const filled = (background: string, text: string) => ({
  backgroundColor: background,
  color: text,
  ':hover': { backgroundColor: background, color: text },
  ':hover:active': { backgroundColor: background, color: text },
});

/** The design's buttons. Add `pill` plus `primary` or `secondary` to a Fluent Button. */
export const useButtonStyles = makeStyles({
  pill: {
    minHeight: '44px',
    minWidth: 'auto',
    fontWeight: 500,
    ...shorthands.borderStyle('none'),
    ...shorthands.borderRadius('999px'),
    // Fluent's own focus ring is a thin inner shadow, which disappears on a black button.
    ...createCustomFocusIndicatorStyle({
      outlineStyle: 'solid',
      outlineWidth: '2px',
      outlineColor: color.ink,
      outlineOffset: '2px',
      boxShadow: 'none',
    }),
  },
  primary: {
    ...filled(color.ink, color.white),
    minHeight: '48px',
    paddingLeft: '28px',
    paddingRight: '28px',
    fontSize: '15px',
    ':hover': { backgroundColor: color.ink, color: color.white, opacity: 0.88 },
  },
  secondary: {
    ...filled(color.soft, color.ink),
    paddingLeft: '18px',
    paddingRight: '18px',
    fontSize: '13px',
    ':hover': { backgroundColor: color.hairline, color: color.ink },
    ':disabled': { backgroundColor: color.soft, color: color.gray },
  },
});
