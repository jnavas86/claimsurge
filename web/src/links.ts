import { createCustomFocusIndicatorStyle, makeStyles, shorthands } from '@fluentui/react-components';
import { color } from './theme';

/** The design's source link: blue, 13, followed by an arrow. Add `source` to a plain link, or to a button
 * with `button` when it does something in place. */
export const useLinkStyles = makeStyles({
  button: {
    ...shorthands.borderStyle('none'),
    backgroundColor: 'transparent',
    padding: 0,
    fontFamily: 'inherit',
    cursor: 'pointer',
    alignSelf: 'flex-start',
  },
  source: {
    display: 'inline-flex',
    alignItems: 'center',
    minHeight: '44px',
    fontSize: '13px',
    color: color.blue,
    textDecorationLine: 'none',
    ':hover': { color: color.blueHover, textDecorationLine: 'underline' },
    ...createCustomFocusIndicatorStyle({
      outlineStyle: 'solid',
      outlineWidth: '2px',
      outlineColor: color.ink,
      outlineOffset: '2px',
      ...shorthands.borderRadius('999px'),
    }),
  },
});
