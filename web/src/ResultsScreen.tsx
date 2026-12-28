import { makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useState, type ReactNode } from 'react';
import { getResults, type Results, type Role } from './api';
import { Assumptions, PRODUCTION } from './Assumptions';
import { PAYMENT_WORDS } from './DecisionActions';
import { capitalized, day, money } from './format';
import { useLinkStyles } from './links';
import { LoadFailure } from './LoadFailure';
import { usePageStyles } from './pageStyles';
import { about, cost, figure, minutesText, project, startingAssumptions, type Assumed } from './projection';
import { color, PHONE } from './theme';
import { useLoad } from './useLoad';

const useStyles = makeStyles({
  column: { gap: '56px' },
  side: { gap: '56px' },
  heading: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px' },
  back: { marginTop: '-40px', marginBottom: '-12px' },
  gray: { color: color.gray },
  small: { fontSize: '13px', color: color.gray },
  section: { display: 'flex', flexDirection: 'column', gap: '12px' },
  // The design's panel, used once, for what matters most: the minutes.
  panel: {
    display: 'flex',
    flexDirection: 'column',
    gap: '20px',
    padding: '32px',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('20px'),
    [PHONE]: { padding: '24px' },
  },
  title: { fontSize: '22px', fontWeight: 500, letterSpacing: '-0.01em', lineHeight: '1.25' },
  figures: { display: 'flex', flexWrap: 'wrap', columnGap: '56px', rowGap: '24px' },
  figure: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '6px', minWidth: '180px' },
  // The demo's own timing, beside the two paths and plainly not one of them.
  beside: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '8px', flex: '1 1 220px' },
  amount: { fontSize: '56px', fontWeight: 300, letterSpacing: '-0.04em', lineHeight: '1' },
  big: { fontSize: '40px', fontWeight: 300, letterSpacing: '-0.025em', lineHeight: '1.1' },
  table: { width: '100%', borderCollapse: 'collapse', textAlign: 'left' },
  column2: { fontSize: '13px', fontWeight: 500, color: color.gray, verticalAlign: 'bottom' },
  rowName: { fontSize: '14px', fontWeight: 400, textAlign: 'left' },
  cell: { padding: '16px 0 16px 16px', borderBottom: `1px solid ${color.hairline}`, verticalAlign: 'top' },
  first: { paddingLeft: 0 },
  value: { width: '22%', fontSize: '20px', fontWeight: 500, letterSpacing: '-0.01em' },
  range: { display: 'block', fontSize: '12px', fontWeight: 400, letterSpacing: 0, color: color.gray },
  // A source link directly under the row it supports.
  source: { display: 'flex', width: 'fit-content' },
  from: { fontSize: '12px', color: color.gray, borderBottomStyle: 'none' },
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  // The design's row: a dot, a title and its status word, with the detail lines under them.
  row: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr) auto',
    columnGap: '16px',
    rowGap: '4px',
    padding: '16px 0',
    borderBottom: `1px solid ${color.hairline}`,
  },
  dot: { width: '10px', height: '10px', marginTop: '7px', ...shorthands.borderRadius('999px') },
  rowTitle: { fontSize: '16px', fontWeight: 500 },
  status: { fontSize: '13px', color: color.gray, textAlign: 'right' },
  details: { gridColumnStart: 2, gridColumnEnd: -1, display: 'flex', flexDirection: 'column', gap: '4px' },
  detail: { fontSize: '14px', color: color.gray },
  // A claim's number as the row's title: a full-size target that doesn't push the rows apart.
  claim: { marginTop: '-11px', marginBottom: '-11px', fontSize: '16px' },
  block: { height: '240px', ...shorthands.borderRadius('20px') },
  short: { height: '72px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
});

/** Capability 10: adjuster minutes for today's path and with ClaimSurge, model cost, the projection and the image
 * test. Every number says whether it was measured in this demo, read from the log, or assumed. */
export function ResultsScreen({ role, onSwitch }: { role: Role; onSwitch: (roleId: string) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const { data, failed, error, retry } = useLoad(getResults);
  const [typed, setTyped] = useState<Assumed>();
  const assumed = typed ?? (data && startingAssumptions(data.assumptions));

  return (
    <main className={page.page} aria-busy={!data && !failed}>
      <div className={mergeClasses(page.main, styles.column)}>
        <div className={styles.heading}>
          <a href="#" className={mergeClasses(link.source, styles.back)}>
            ← Back
          </a>
          <h1 className={page.title}>Results</h1>
          <p className={styles.gray}>
            What this demo measured, what it read from the agents’ log, and what it assumes. Everything is made up.
          </p>
        </div>
        {failed ? (
          <LoadFailure error={error} message="The results couldn’t be read." onRetry={retry} />
        ) : !data || !assumed ? (
          <Skeleton aria-label="Loading">
            <SkeletonItem className={styles.block} />
          </Skeleton>
        ) : (
          <>
            <Minutes results={data} assumed={assumed} role={role} onSwitch={onSwitch} />
            <Cost results={data} />
            <Projection results={data} assumed={assumed} />
            <Assumptions
              source={data.assumptions}
              values={assumed}
              onChange={setTyped}
              onReset={() => setTyped(undefined)}
            />
            <ImageTest test={data.image_test} />
          </>
        )}
      </div>
      {!failed && (
        <aside className={mergeClasses(page.side, styles.side)}>
          {data ? (
            <>
              <TimedClaims timed={data.timed} canOpen={role.id === 'adjuster'} />
              <TestCases corrections={data.corrections} />
            </>
          ) : (
            <Skeleton aria-label="Loading">
              {[1, 2, 3].map((block) => (
                <SkeletonItem key={block} className={styles.short} />
              ))}
            </Skeleton>
          )}
        </aside>
      )}
    </main>
  );
}

function jumpTo(id: string) {
  const target = document.getElementById(id);
  target?.scrollIntoView();
  target?.focus({ preventScroll: true });
}

/** A link to what's behind a number, further down the page. */
function Behind({ to, children }: { to: string; children: ReactNode }) {
  const link = useLinkStyles();
  return (
    <button type="button" className={mergeClasses(link.source, link.button)} onClick={() => jumpTo(to)}>
      {children} →
    </button>
  );
}

const claimsWord = (n: number) => `${n} ${n === 1 ? 'claim' : 'claims'}`;

function Minutes({
  results,
  assumed,
  role,
  onSwitch,
}: {
  results: Results;
  assumed: Assumed;
  role: Role;
  onSwitch: (roleId: string) => void;
}) {
  const styles = useStyles();
  const link = useLinkStyles();
  const { minutes, percent } = project(assumed, results.assumptions);
  const timed = results.timed_minutes;
  const counted = results.timed.filter((row) => !row.still_waiting).length;
  const gap = (from: number, to: number) => `${figure(Math.abs(from - to))} minutes ${from >= to ? 'less' : 'more'}`;

  return (
    <section className={styles.panel} aria-labelledby="minutes-title">
      <h2 id="minutes-title" className={styles.title}>
        Adjuster minutes per claim
      </h2>
      <div className={styles.figures}>
        <div className={styles.figure}>
          <span>Today’s path</span>
          <span className={styles.amount}>{figure(minutes.today)}</span>
          <span className={styles.small}>
            Assumption. Range {figure(minutes.low)} to {figure(minutes.high)}.
          </span>
          <Behind to="today-step-title">Today’s steps</Behind>
        </div>
        <div className={styles.figure}>
          <span>With ClaimSurge</span>
          <span className={styles.amount}>{figure(minutes.claimsurge)}</span>
          <span className={styles.small}>Projection, not measured.</span>
          <Behind to="claimsurge-step-title">ClaimSurge’s steps</Behind>
        </div>
        <div className={styles.beside}>
          {timed === null ? (
            <>
              <p>Timed in this demo: not timed yet.</p>
              <p className={styles.small}>Decide a claim as the desk adjuster and its time appears here.</p>
              {role.id === 'adjuster' ? (
                <a href="#" className={link.source}>
                  Your claims →
                </a>
              ) : (
                <button
                  type="button"
                  className={mergeClasses(link.source, link.button)}
                  onClick={() => onSwitch('adjuster')}
                >
                  Switch to the desk adjuster →
                </button>
              )}
            </>
          ) : (
            <>
              <p>
                Timed in this demo: {minutesText(timed * 60)} a claim on {claimsWord(counted)}, by whoever played the
                adjuster on made-up claims. A real review takes longer.
              </p>
              <Behind to="timed-title">Each claim’s time</Behind>
            </>
          )}
        </div>
      </div>
      {minutes.today !== null && minutes.claimsurge !== null && (
        <div>
          <p>
            {gap(minutes.today, minutes.claimsurge)} per claim with ClaimSurge, projected. Today’s minutes and
            ClaimSurge’s are both assumptions, so this isn’t a measured saving.
          </p>
          {minutes.faster !== null && (
            <p className={styles.gray}>
              If today’s path were {figure(percent)}% faster than assumed ({figure(minutes.faster)} minutes):{' '}
              {gap(minutes.faster, minutes.claimsurge)}.
            </p>
          )}
        </div>
      )}
      <p className={styles.small}>
        Desk adjuster minutes only. Field inspections and contractors’ work come on top, in both.
      </p>
    </section>
  );
}

function Cost({ results }: { results: Results }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const { claims, total_usd, per_claim_usd } = results.cost;
  return (
    <section className={styles.section} aria-labelledby="cost-title">
      <h2 id="cost-title" className={page.section}>
        Model cost per claim
      </h2>
      {per_claim_usd === null ? (
        <p className={page.empty}>Appears once an agent has called a model on a claim.</p>
      ) : (
        <>
          <p className={styles.big}>{cost(per_claim_usd)}</p>
          <p className={styles.small}>
            Read from the agents’ log: {cost(total_usd)} of model calls on {claimsWord(claims)}, at the list prices of
            December 24. The app, the database and people’s time aren’t in it.
          </p>
        </>
      )}
      <div>
        <p>
          Demo claims are short; the production estimate assumes about 30 pieces of agent work a claim, about 3 cents.
        </p>
        <a href={PRODUCTION} target="_blank" rel="noreferrer" className={link.source}>
          Production estimate →
        </a>
      </div>
    </section>
  );
}

function Projection({ results, assumed }: { results: Results; assumed: Assumed }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const p = project(assumed, results.assumptions);
  const cell = styles.cell;
  const name = mergeClasses(styles.cell, styles.first, styles.rowName);
  const value = mergeClasses(styles.cell, styles.value);
  const range = (low: number | null, high: number | null, digits: number) => (
    <span className={styles.range}>
      Range {figure(low, digits)} to {figure(high, digits)}
    </span>
  );
  // "3 cents", or "0.5 cents" below a cent.
  const perClaim = p.cents === null ? '—' : figure(p.cents, p.cents < 1 ? 2 : 0);
  return (
    <section className={styles.section} aria-labelledby="projection-title">
      <h2 id="projection-title" className={page.section}>
        At {figure(p.claims, 0)} claims
      </h2>
      <table className={styles.table} aria-labelledby="projection-title">
        <thead>
          <tr>
            <td className={mergeClasses(cell, styles.first)} />
            <th scope="col" className={mergeClasses(cell, styles.column2)}>
              Today’s path
            </th>
            <th scope="col" className={mergeClasses(cell, styles.column2)}>
              With ClaimSurge
            </th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row" className={name}>
              Desk adjusters needed to decide them all in {figure(p.days)} days
            </th>
            <td className={value}>
              {figure(p.needed.today, 0)}
              {range(p.needed.low, p.needed.high, 0)}
            </td>
            <td className={value}>{figure(p.needed.claimsurge, 0)}</td>
          </tr>
          <tr>
            <th scope="row" className={name}>
              Days to decide them all with {figure(p.adjusters, 0)} desk adjusters, an example
            </th>
            <td className={value}>
              {figure(p.toClear.today)}
              {range(p.toClear.low, p.toClear.high, 1)}
            </td>
            <td className={value}>{figure(p.toClear.claimsurge)}</td>
          </tr>
          <tr>
            <th scope="row" className={name}>
              Model cost for all of them, estimated for production
              <a href={PRODUCTION} target="_blank" rel="noreferrer" className={mergeClasses(link.source, styles.source)}>
                Production estimate →
              </a>
            </th>
            <td className={value}>None</td>
            <td className={value}>
              {about(p.modelCost)}
              <span className={styles.range}>
                An estimate, about {perClaim} {perClaim === '1' ? 'cent' : 'cents'} a claim
              </span>
            </td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" className={mergeClasses(name, styles.from)}>
              What each column comes from
            </th>
            <td className={mergeClasses(cell, styles.from)}>Assumptions</td>
            <td className={mergeClasses(cell, styles.from)}>Assumptions, and the production estimate</td>
          </tr>
        </tfoot>
      </table>
      {p.minutes.faster !== null && (
        <p>
          If today’s path were {figure(p.percent)}% faster: {figure(p.needed.faster, 0)} desk adjusters, or{' '}
          {figure(p.toClear.faster)} days.
        </p>
      )}
      <p className={styles.small}>
        A projection, not a load test and not a measured saving. It counts the desk adjuster’s time only: waiting for
        policyholders, inspections and repairs isn’t in it.
      </p>
    </section>
  );
}

function Row({ dot, title, status, details }: { dot: string; title: ReactNode; status: string; details: string[] }) {
  const styles = useStyles();
  return (
    <li className={styles.row}>
      <span className={styles.dot} style={{ backgroundColor: dot }} aria-hidden="true" />
      <span className={styles.rowTitle}>{title}</span>
      <span className={styles.status}>{status}</span>
      <div className={styles.details}>
        {details.map((line) => (
          <span key={line} className={styles.detail}>
            {line}
          </span>
        ))}
      </div>
    </li>
  );
}

function ImageTest({ test }: { test: Results['image_test'] }) {
  const styles = useStyles();
  const page = usePageStyles();
  const of = (n: number) => `${n} of ${test.readings}`;
  return (
    <section className={styles.section} aria-labelledby="image-title">
      <h2 id="image-title" className={page.section}>
        Image test
      </h2>
      <p className={styles.gray}>
        How the evidence agent read the damage to the house on made-up, AI-generated pictures, against the level each
        picture was made with. Measured in this demo on {day(test.date)}: {test.claims} claims, read {test.runs} times
        each by {test.model}.
      </p>
      <ul className={styles.list}>
        <Row dot={color.green} title="Matched the planted level" status={of(test.matched)} details={[]} />
        <Row
          dot={color.amber}
          title="Said it couldn’t tell"
          status={of(test.unsure)}
          details={['It can say no picture shows the house, but it has no “unsure” between the levels.']}
        />
        <Row
          dot={color.red}
          title="Missed"
          status={of(test.misses.length)}
          details={test.misses.map(
            (miss) =>
              `${miss.claim_id}: made ${miss.planted}, read as ${miss.read}, in reading ${miss.run} of ${test.runs}.`,
          )}
        />
      </ul>
      <p className={styles.small}>
        Not a blind test: pictures and instructions were adjusted while building. It shows planted cases are handled, not
        how well it reads real storm damage.
      </p>
    </section>
  );
}

function TimedClaims({ timed, canOpen }: { timed: Results['timed']; canOpen: boolean }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  return (
    <section className={styles.section} aria-labelledby="timed-title">
      <h2 id="timed-title" tabIndex={-1} className={page.section}>
        Timed in this demo
      </h2>
      {timed.length ? (
        <ul className={styles.list}>
          {timed.map((row) => (
            <Row
              key={row.case_id}
              dot={row.still_waiting ? color.amber : color.green}
              title={
                canOpen ? (
                  <a href={`#${row.case_id}`} className={mergeClasses(link.source, styles.claim)}>
                    {row.case_id}
                  </a>
                ) : (
                  row.case_id
                )
              }
              status={row.still_waiting ? 'Not counted yet' : 'Counted'}
              details={[
                `${minutesText(row.seconds)} counted, measured in this demo.`,
                ...(row.open_seconds === null
                  ? []
                  : [`${minutesText(row.open_seconds)} from first opening to last decision, read from the log.`]),
                ...(row.still_waiting ? ['A payment on it still waits for a decision.'] : []),
              ]}
            />
          ))}
        </ul>
      ) : (
        <p className={page.empty}>Not timed yet. Claims decided as the desk adjuster appear here with their time.</p>
      )}
      <p className={styles.small}>
        How it’s timed: from opening a claim to the last decision on it, by whoever acts as the desk adjuster. Only time
        with the claim on screen and in use counts: a pause over 2 minutes counts as 2 minutes, and a hidden page
        doesn’t count.
      </p>
    </section>
  );
}

function TestCases({ corrections }: { corrections: Results['corrections'] }) {
  const styles = useStyles();
  const page = usePageStyles();
  return (
    <section className={styles.section} aria-labelledby="cases-title">
      <h2 id="cases-title" className={page.section}>
        Kept as test cases
      </h2>
      {corrections.length ? (
        <ul className={styles.list}>
          {corrections.map((each, i) => (
            <Row
              key={`${each.case_id}-${i}`}
              dot={color.amber}
              title={each.case_id}
              status={capitalized(each.action)}
              details={[
                `${capitalized(PAYMENT_WORDS[each.payment])}${
                  each.recommended_amount === null ? '' : `, recommended ${money(each.recommended_amount)}`
                }${each.amount === null ? '' : `, approved ${money(each.amount)}`}.`,
                `“${each.reason}”`,
              ]}
            />
          ))}
        </ul>
      ) : (
        <p className={page.empty}>
          A changed amount or a send-back will appear here, kept with what the agents read, to test them again.
        </p>
      )}
    </section>
  );
}
