import { makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useState } from 'react';
import type { Now, Step } from './api';
import { moment } from './format';
import { WorkingDot } from './labels';
import { usePageStyles } from './pageStyles';
import { color } from './theme';

const useStyles = makeStyles({
  section: { scrollMarginTop: '24px' },
  heading: {
    display: 'flex',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    alignItems: 'baseline',
    gap: '12px',
    marginBottom: '8px',
  },
  total: { fontSize: '13px', color: color.gray },
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  step: { padding: '16px 0', borderBottom: `1px solid ${color.hairline}` },
  // A step that arrives while the claim is on screen fades in, unless motion is reduced.
  arrived: {
    animationName: { from: { opacity: 0 } },
    animationDuration: '400ms',
    '@media (prefers-reduced-motion: reduce)': { animationName: 'none' },
  },
  started: { fontSize: '13px', color: color.gray, marginBottom: '8px' },
  row: { display: 'flex', gap: '16px' },
  at: { flex: '0 0 36px', fontSize: '13px', color: color.gray },
  // The pulsing dot sits where the time goes, level with the name beside it.
  working: { display: 'flex', alignItems: 'center', height: '22px' },
  did: { flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: '3px' },
  title: { display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'baseline', columnGap: '12px' },
  who: { fontSize: '14px', fontWeight: 500 },
  by: { fontSize: '13px', color: color.gray },
  what: { fontSize: '14px', color: color.gray, overflowWrap: 'anywhere' },
  block: { height: '64px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
});

const elapsed = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

const lasted = (seconds: number) =>
  seconds < 1 ? 'Under a second' : `${Math.round(seconds)} ${Math.round(seconds) === 1 ? 'second' : 'seconds'}`;

const decidedBy = (step: Step) =>
  step.decided_by === 'rule' ? 'Decided by a rule' : `Decided by an agent${step.requested ? ' at the adjuster’s request' : ''}`;

// Model costs are fractions of a cent, so those are shown to one figure.
const spent = (cost: number) =>
  cost === 0 ? '$0' : cost >= 0.01 ? `$${cost.toFixed(2)}` : `$${cost.toLocaleString('en-US', { maximumSignificantDigits: 1 })}`;

/** What the agents did on this claim, from its log: each step, who took it, who decided it and why. While they work,
 * the newest row says what they're doing now. */
export function AgentLog({ steps, now }: { steps: Step[]; now: Now | null }) {
  const styles = useStyles();
  const page = usePageStyles();
  const [there] = useState(steps.length); // the steps already logged when the claim opened
  const seconds = steps.reduce((total, step) => total + step.seconds, 0);
  const cost = steps.reduce((total, step) => total + step.cost_usd, 0);
  const runs = new Set(steps.map((step) => step.run)).size;
  return (
    <section id="record-log" tabIndex={-1} className={styles.section} aria-labelledby="log-title">
      <div className={styles.heading}>
        <h2 id="log-title" className={page.section} tabIndex={-1}>
          What the agents did
        </h2>
        {steps.length > 0 && (
          <span className={styles.total}>
            {lasted(seconds)} · {spent(cost)}
          </span>
        )}
      </div>
      {steps.length > 0 && (
        <ol className={styles.list}>
          {steps.map((step, index) => (
            <li key={index} className={mergeClasses(styles.step, index >= there && styles.arrived)}>
              {runs > 1 && step.run !== steps[index - 1]?.run && <p className={styles.started}>{moment(step.run_started)}</p>}
              <div className={styles.row}>
                <span className={styles.at}>{elapsed(step.after_s)}</span>
                <div className={styles.did}>
                  <div className={styles.title}>
                    <span className={styles.who}>{step.who}</span>
                    <span className={styles.by}>{decidedBy(step)}</span>
                  </div>
                  <span className={styles.what}>{step.what}</span>
                  {step.why && <span className={styles.what}>Why: {step.why}</span>}
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}
      {/* Always there, so a screen reader hears what appears in it. */}
      <div role="status">
        {now && (
          <div className={mergeClasses(styles.row, styles.step)}>
            <span className={styles.at}>
              <span className={styles.working}>
                <WorkingDot />
              </span>
            </span>
            <div className={styles.did}>
              <span className={styles.who}>{now.who}</span>
              <span className={styles.what}>{now.what}</span>
            </div>
          </div>
        )}
      </div>
      {!steps.length && !now && <p className={page.empty}>Each step the agents take on this claim will appear here.</p>}
    </section>
  );
}

export function LogLoading() {
  const styles = useStyles();
  return (
    <Skeleton aria-hidden="true">
      {[1, 2, 3].map((row) => (
        <SkeletonItem key={row} className={styles.block} />
      ))}
    </Skeleton>
  );
}
