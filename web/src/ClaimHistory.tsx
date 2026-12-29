import { makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useState } from 'react';
import type { Case } from './api';
import { messageTime } from './format';
import { historyOf, type Kind } from './history';
import { useLinkStyles } from './links';
import { Mark, type Actor } from './marks';
import { usePageStyles } from './pageStyles';
import { color } from './theme';

const useStyles = makeStyles({
  section: { scrollMarginTop: '24px' },
  heading: {
    display: 'flex',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    alignItems: 'baseline',
    columnGap: '12px',
  },
  total: { fontSize: '13px', color: color.gray },
  about: { marginTop: '4px', marginBottom: '24px', fontSize: '13px', color: color.gray, textWrap: 'pretty' },
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  row: {
    position: 'relative',
    display: 'grid',
    gridTemplateColumns: '28px minmax(0, 1fr)',
    columnGap: '12px',
    paddingBottom: '24px',
  },
  // The line runs from this mark's center to the next one's, behind both.
  joined: {
    '::before': {
      content: '""',
      position: 'absolute',
      left: '13.5px',
      top: '14px',
      bottom: '-14px',
      width: '1px',
      backgroundColor: color.hairline,
    },
  },
  // A row that arrives while the claim is on screen fades in, unless motion is reduced.
  arrived: {
    animationName: { from: { opacity: 0 } },
    animationDuration: '400ms',
    '@media (prefers-reduced-motion: reduce)': { animationName: 'none' },
  },
  // The name sits level with the middle of its mark.
  body: { display: 'flex', flexDirection: 'column', gap: '3px', minWidth: 0, paddingTop: '3px' },
  title: { display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'baseline', columnGap: '12px' },
  who: { fontSize: '14px', fontWeight: 500 },
  tag: { fontSize: '12px', color: color.gray, whiteSpace: 'nowrap' },
  text: { fontSize: '14px', color: color.gray, overflowWrap: 'anywhere' },
  decision: { color: color.ink, fontWeight: 500 },
  // The link keeps its 44px to tap, without adding that much space around its one line of text.
  link: { alignSelf: 'flex-start', marginTop: '-8px', marginBottom: '-12px' },
  block: { height: '64px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
});

const ACTOR: Record<Kind, Actor> = {
  Agent: 'agent',
  Rule: 'rule',
  Policyholder: 'policyholder',
  Adjuster: 'staff',
  SIU: 'staff',
};

const lasted = (seconds: number) =>
  seconds < 1 ? 'under a second' : `${Math.round(seconds)} ${Math.round(seconds) === 1 ? 'second' : 'seconds'}`;

// Model costs are fractions of a cent, so those are shown to two figures.
const spent = (cost: number) =>
  cost === 0 ? '$0' : cost >= 0.01 ? `$${cost.toFixed(2)}` : `$${cost.toLocaleString('en-US', { maximumSignificantDigits: 2 })}`;

/** The claim's history, oldest first: what the rules, the agents and people did, and why. While the agents work, the
 * newest row says what they're doing now. */
export function ClaimHistory({ found }: { found: Case }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const entries = historyOf(found);
  const [there] = useState(() => new Set(entries.map((entry) => entry.key))); // the rows there when the claim opened
  const seconds = found.steps.reduce((total, step) => total + step.seconds, 0);
  const cost = found.steps.reduce((total, step) => total + step.cost_usd, 0);
  const now = found.now;
  return (
    <section id="record-log" tabIndex={-1} className={styles.section} aria-labelledby="log-title">
      <div className={styles.heading}>
        <h2 id="log-title" className={page.section} tabIndex={-1}>
          Claim history
        </h2>
        {found.steps.some((step) => step.who !== 'Rules') && (
          <span className={styles.total}>
            Agents: {lasted(seconds)} · {spent(cost)}
          </span>
        )}
      </div>
      <p className={styles.about}>Everything that happened on this claim, in order: rules, agents and people.</p>
      <ol className={styles.list}>
        {entries.map((entry, index) => (
          <li
            key={entry.key}
            className={mergeClasses(
              styles.row,
              (index < entries.length - 1 || !!now) && styles.joined,
              !there.has(entry.key) && styles.arrived,
            )}
          >
            <Mark actor={ACTOR[entry.kind]} name={entry.who} />
            <div className={styles.body}>
              <div className={styles.title}>
                <span className={styles.who}>{entry.who}</span>
                <span className={styles.tag}>
                  {entry.kind} · {messageTime(entry.time)}
                </span>
              </div>
              <p className={mergeClasses(styles.text, entry.decision && styles.decision)}>{entry.text}</p>
              {entry.why && <p className={styles.text}>Why: {entry.why}</p>}
              {entry.claimLink && (
                <a href="/claims-system" target="_blank" rel="noreferrer" className={mergeClasses(link.source, styles.link)}>
                  Claims system, claim {found.case_id} →
                </a>
              )}
            </div>
          </li>
        ))}
      </ol>
      {/* Always there, so a screen reader hears what appears in it. */}
      <div role="status">
        {now && (
          <div className={styles.row}>
            <Mark actor="agent" working />
            <div className={styles.body}>
              <div className={styles.title}>
                <span className={styles.who}>{now.who}</span>
                <span className={styles.tag}>Agent · now</span>
              </div>
              <p className={styles.text}>{now.what}</p>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

export function HistoryLoading() {
  const styles = useStyles();
  return (
    <Skeleton aria-hidden="true">
      {[1, 2, 3].map((row) => (
        <SkeletonItem key={row} className={styles.block} />
      ))}
    </Skeleton>
  );
}
