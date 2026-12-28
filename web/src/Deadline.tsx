import { makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { color } from './theme';

const STATUTE = 'https://m.flsenate.gov/statutes/627.70131';
const LAST_DAYS = 10; // a claim this close to its 60th day is marked

const useStyles = makeStyles({
  days: { display: 'inline-flex', alignItems: 'center', gap: '10px', fontVariantNumeric: 'tabular-nums' },
  close: { color: color.ink, fontWeight: 500 },
  dot: { flexShrink: 0, width: '10px', height: '10px', ...shorthands.borderRadius('999px'), backgroundColor: color.red },
  note: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', marginTop: '48px', color: color.gray },
  title: { color: color.ink, marginBottom: '8px' },
  modeled: { fontSize: '13px' },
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

/** What the days count, under which law, and what isn't modeled. */
export function DeadlineNote() {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  return (
    <section className={styles.note} aria-labelledby="deadline-title">
      <h2 id="deadline-title" className={mergeClasses(page.section, styles.title)}>
        Days left to pay or deny
      </h2>
      <p>60 days from when the insurer received notice of the claim.</p>
      <a className={link.source} href={STATUTE} target="_blank" rel="noreferrer">
        Florida Statutes 627.70131(7)(a) →
      </a>
      <p className={styles.modeled}>
        Not modeled: up to 30 more days that regulators can order in a declared emergency; pauses during mediation or
        other dispute resolution, and while a policyholder is late with requested information; and the excuse for a
        policyholder’s fraud or lack of cooperation.
      </p>
    </section>
  );
}
