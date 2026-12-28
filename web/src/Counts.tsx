import { createCustomFocusIndicatorStyle, makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import type { CaseLine } from './api';
import { color, PHONE } from './theme';

export type Count = NonNullable<CaseLine['count']>;

// The four numbers above the list, and what each says when nothing is left to show.
export const COUNTS: { count: Count; label: string; nothing: string }[] = [
  { count: 'ready', label: 'Ready to decide', nothing: 'Nothing is ready for your decision.' },
  {
    count: 'waiting_on_policyholder',
    label: 'Waiting on the policyholder',
    nothing: 'Nothing is waiting on a policyholder.',
  },
  { count: 'sent_back', label: 'Sent back', nothing: 'Nothing has been sent back.' },
  { count: 'decided', label: 'Decided', nothing: 'Nothing is decided yet.' },
];

const useStyles = makeStyles({
  counts: {
    display: 'grid',
    gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
    gap: '8px',
    // The numbers line up with the text above them.
    marginTop: '24px',
    marginLeft: '-16px',
    marginRight: '-16px',
    [PHONE]: { gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' },
  },
  count: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-start',
    justifyContent: 'flex-start',
    gap: '4px',
    padding: '12px 16px',
    ...shorthands.borderStyle('none'),
    ...shorthands.borderRadius('16px'),
    backgroundColor: 'transparent',
    color: color.gray,
    fontFamily: 'inherit',
    fontSize: '13px',
    textAlign: 'left',
    cursor: 'pointer',
    ':hover > span:last-child': { textDecorationLine: 'underline' },
    ...createCustomFocusIndicatorStyle({
      outlineStyle: 'solid',
      outlineWidth: '2px',
      outlineColor: color.ink,
      outlineOffset: '2px',
      ...shorthands.borderRadius('16px'),
    }),
  },
  selected: { backgroundColor: color.soft, color: color.ink, fontWeight: 500 },
  number: {
    color: color.ink,
    fontSize: '32px',
    fontWeight: 300,
    letterSpacing: '-0.03em',
    lineHeight: '1.1',
    fontVariantNumeric: 'tabular-nums',
  },
});

/** The backlog at a glance. Selecting a number shows only those claims; selecting it again shows all. */
export function Counts({
  lines,
  selected,
  onSelect,
}: {
  lines: CaseLine[];
  selected: Count | null;
  onSelect: (count: Count | null) => void;
}) {
  const styles = useStyles();
  return (
    <div className={styles.counts} role="group" aria-label="Show only">
      {COUNTS.map(({ count, label }) => (
        <button
          key={count}
          type="button"
          className={mergeClasses(styles.count, selected === count && styles.selected)}
          aria-pressed={selected === count}
          onClick={() => onSelect(selected === count ? null : count)}
        >
          <span className={styles.number}>{lines.filter((line) => line.count === count).length}</span>{' '}
          <span>{label}</span>
        </button>
      ))}
    </div>
  );
}
