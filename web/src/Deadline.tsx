import { makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import { useLinkStyles } from './links';
import { color } from './theme';

const STATUTE = 'https://m.flsenate.gov/statutes/627.70131';
const LAST_DAYS = 10; // a claim this close to its 60th day is marked

const useStyles = makeStyles({
  days: { display: 'inline-flex', alignItems: 'center', gap: '10px', fontVariantNumeric: 'tabular-nums' },
  close: { color: color.ink, fontWeight: 500 },
  dot: { flexShrink: 0, width: '10px', height: '10px', ...shorthands.borderRadius('999px'), backgroundColor: color.red },
  note: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '8px', fontSize: '13px', color: color.gray },
  madeUp: { fontSize: '14px' },
});

/** The days left to pay or deny a claim, marked in its last days. */
export function DaysLeft({ days }: { days: number }) {
  const styles = useStyles();
  const close = days <= LAST_DAYS;
  let words = `${days} ${days === 1 ? 'day' : 'days'} left`;
  if (days === 0) words = 'Due today';
  if (days < 0) words = `${-days} ${days === -1 ? 'day' : 'days'} past the 60`;
  return (
    <span className={mergeClasses(styles.days, close && styles.close)}>
      {close && <span className={styles.dot} aria-hidden="true" />}
      {words}
    </span>
  );
}

/** What the days count, what isn't modeled, and that the simulated claims' notice dates are made up. */
export function DeadlineNote() {
  const styles = useStyles();
  const link = useLinkStyles();
  return (
    <div className={styles.note}>
      <p>
        Days left count down the 60 days an insurer has to pay or deny a claim, from when it received notice of it.
        Not modeled: up to 30 more days that regulators can order in a declared emergency; pauses during mediation or
        other dispute resolution, and while a policyholder is late with requested information; and the excuse for a
        policyholder’s fraud or lack of cooperation.
      </p>
      <a className={link.source} href={STATUTE} target="_blank" rel="noreferrer">
        Florida Statutes 627.70131(7)(a) →
      </a>
      <p className={styles.madeUp}>
        Notice dates on simulated claims are made up, as if the policyholder told the insurer earlier, to show how the
        deadline works.
      </p>
    </div>
  );
}
