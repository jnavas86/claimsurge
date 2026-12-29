import { makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import type { CaseLine, Evidence, Urgency } from './api';
import { floridaDay } from './format';
import { color } from './theme';

const useStyles = makeStyles({
  urgency: { fontSize: '12px', fontWeight: 500, lineHeight: '1.55', whiteSpace: 'nowrap' },
  // design.md's chip marks the homes that can't be lived in. A standard claim is a plain gray word.
  chip: {
    color: color.urgencyText,
    backgroundColor: color.urgencyFill,
    padding: '2px 10px',
    ...shorthands.borderRadius('999px'),
  },
  standard: { color: color.gray },
  status: { display: 'inline-flex', alignItems: 'center', gap: '10px', fontSize: '13px', color: color.gray },
  dot: { display: 'inline-block', flexShrink: 0, width: '10px', height: '10px', ...shorthands.borderRadius('999px') },
  // design.md's "agent is working" dot, which stays still when motion is reduced.
  pulse: {
    backgroundColor: color.ink,
    animationName: { '50%': { opacity: 0.25 } },
    animationDuration: '1.6s',
    animationIterationCount: 'infinite',
    '@media (prefers-reduced-motion: reduce)': { animationName: 'none' },
  },
});

export const evidenceColor = (evidence: Evidence) => (evidence === 'Complete' ? color.green : color.amber);

export function UrgencyLabel({ urgency }: { urgency: Urgency }) {
  const styles = useStyles();
  return (
    <span className={mergeClasses(styles.urgency, urgency === 'Standard' ? styles.standard : styles.chip)}>
      {urgency}
    </span>
  );
}

/** The evidence label as design.md shows a status: a dot and words in gray. `note` says what an advance waits for. */
export function EvidenceStatus({ evidence, note }: { evidence: Evidence; note?: string | null }) {
  const styles = useStyles();
  return (
    <span className={styles.status}>
      <span className={styles.dot} style={{ backgroundColor: evidenceColor(evidence) }} aria-hidden="true" />
      Evidence {evidence.toLowerCase()}
      {note && ` · ${note}`}
    </span>
  );
}

/** An SIU review on a claim, as design.md shows a status: a dot and words in gray. Red only once it's overdue. */
export function ReviewMark({ review }: { review: NonNullable<CaseLine['siu_review']> }) {
  const styles = useStyles();
  if (review.status === 'cleared') return null;
  const late = review.status === 'open' && !!review.escalated_at;
  const words =
    review.status === 'confirmed'
      ? 'SIU finding confirmed'
      : `SIU review ${late ? 'overdue since' : 'due'} ${floridaDay(review.due_at)}`;
  return (
    <span className={styles.status}>
      <span className={styles.dot} style={{ backgroundColor: late ? color.red : color.amber }} aria-hidden="true" />
      {words}
    </span>
  );
}

export function WorkingDot() {
  const styles = useStyles();
  return <span className={mergeClasses(styles.dot, styles.pulse)} aria-hidden="true" />;
}
