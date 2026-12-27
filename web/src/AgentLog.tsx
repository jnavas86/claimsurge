import { makeStyles, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import type { Step } from './api';
import { moment } from './format';
import { usePageStyles } from './pageStyles';
import { color } from './theme';

const useStyles = makeStyles({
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
  started: { fontSize: '13px', color: color.gray, marginBottom: '8px' },
  row: { display: 'flex', gap: '16px' },
  at: { flex: '0 0 36px', fontSize: '13px', color: color.gray },
  did: { flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: '3px' },
  who: { fontSize: '14px', fontWeight: 500 },
  what: { fontSize: '14px', color: color.gray, overflowWrap: 'anywhere' },
  block: { height: '64px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
});

const elapsed = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

const lasted = (seconds: number) =>
  seconds < 1 ? 'Under a second' : `${Math.round(seconds)} ${Math.round(seconds) === 1 ? 'second' : 'seconds'}`;

// Model costs are fractions of a cent, so those are shown to one figure.
const spent = (cost: number) =>
  cost === 0 ? '$0' : cost >= 0.01 ? `$${cost.toFixed(2)}` : `$${cost.toLocaleString('en-US', { maximumSignificantDigits: 1 })}`;

/** What the agents did on this claim, from its log: each step, who took it and why. */
export function AgentLog({ steps }: { steps: Step[] }) {
  const styles = useStyles();
  const page = usePageStyles();
  const seconds = steps.reduce((total, step) => total + step.seconds, 0);
  const cost = steps.reduce((total, step) => total + step.cost_usd, 0);
  const runs = new Set(steps.map((step) => step.run)).size;
  return (
    <section aria-labelledby="log-title">
      <div className={styles.heading}>
        <h2 id="log-title" className={page.section}>
          What the agents did
        </h2>
        {steps.length > 0 && (
          <span className={styles.total}>
            {lasted(seconds)} · {spent(cost)}
          </span>
        )}
      </div>
      {steps.length ? (
        <ol className={styles.list}>
          {steps.map((step, index) => (
            <li key={index} className={styles.step}>
              {runs > 1 && step.run !== steps[index - 1]?.run && <p className={styles.started}>{moment(step.run_started)}</p>}
              <div className={styles.row}>
                <span className={styles.at}>{elapsed(step.after_s)}</span>
                <div className={styles.did}>
                  <span className={styles.who}>{step.who}</span>
                  <span className={styles.what}>{step.what}</span>
                </div>
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className={page.empty}>Each step the agents take on this claim will appear here.</p>
      )}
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
