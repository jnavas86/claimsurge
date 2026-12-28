import { makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import { initials } from './format';
import { WorkingDot } from './labels';
import { color } from './theme';

/** Who did something: an agent, a rule, the policyholder, or a person at the insurer (the adjuster, and the
 * supervisor and SIU investigator once they act on claims). */
export type Actor = 'agent' | 'rule' | 'policyholder' | 'staff';

const useStyles = makeStyles({
  // Above the history's line, which runs behind each mark.
  mark: {
    position: 'relative',
    zIndex: 1,
    boxSizing: 'border-box',
    display: 'flex',
    flexShrink: 0,
    alignItems: 'center',
    justifyContent: 'center',
    width: '28px',
    height: '28px',
    backgroundColor: color.white,
    fontSize: '11px',
    fontWeight: 500,
    lineHeight: '1',
    ...shorthands.borderRadius('999px'),
  },
  large: { width: '32px', height: '32px' },
  agent: { ...shorthands.border('1.5px', 'solid', color.ink) },
  rule: { ...shorthands.border('1px', 'solid', color.outline) },
  policyholder: { backgroundColor: color.soft, color: color.ink },
  staff: { backgroundColor: color.ink, color: color.white },
});

/** A round mark: a spark for an agent, a check for a rule, initials for a person. It's decoration, so the words
 * beside it say the same. While an agent works, the pulsing dot takes the spark's place. */
export function Mark({ actor, name = '', size = 28, working }: {
  actor: Actor;
  name?: string;
  size?: 28 | 32;
  working?: boolean;
}) {
  const styles = useStyles();
  const glyph = size === 32 ? 16 : 14;
  return (
    <span className={mergeClasses(styles.mark, size === 32 && styles.large, styles[actor])} aria-hidden="true">
      {working ? (
        <WorkingDot />
      ) : actor === 'agent' ? (
        <svg width={glyph} height={glyph} viewBox="0 0 14 14">
          <path
            d="M7 1.5L8.3 5.7L12.5 7L8.3 8.3L7 12.5L5.7 8.3L1.5 7L5.7 5.7Z"
            fill="none"
            stroke={color.ink}
            strokeWidth="1.3"
            strokeLinejoin="round"
          />
        </svg>
      ) : actor === 'rule' ? (
        <svg width={glyph} height={glyph} viewBox="0 0 14 14">
          <path
            d="M3 7.4l2.6 2.6L11 4.6"
            fill="none"
            stroke={color.gray}
            strokeWidth="1.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      ) : (
        initials(name)
      )}
    </span>
  );
}
