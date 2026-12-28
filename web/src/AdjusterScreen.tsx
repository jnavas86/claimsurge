import { createCustomFocusIndicatorStyle, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useEffect, useRef, useState } from 'react';
import { getCases, type CaseLine, type PaymentKind } from './api';
import { CaseView } from './CaseView';
import { money } from './format';
import { evidenceColor, UrgencyLabel, WorkingDot } from './labels';
import { useLinkStyles } from './links';
import { LoadFailure } from './LoadFailure';
import { usePageStyles } from './pageStyles';
import { useSampleAnswers } from './sampleAnswers';
import { color, PHONE } from './theme';
import { useAddressHash } from './useAddressHash';
import { useLoad } from './useLoad';

// The queue's parts, in the order the app sends them.
const PARTS: { group: CaseLine['group']; title: string }[] = [
  { group: 'ready', title: 'Ready for your decision' },
  { group: 'not_ready', title: 'Not ready yet' },
  { group: 'unchecked', title: 'Not checked yet' },
  { group: 'sent_back', title: 'Sent back' },
  { group: 'decided', title: 'Decided' },
  { group: 'no_claim', title: 'No claim filed' },
];

const useStyles = makeStyles({
  gray: { color: color.gray },
  working: { display: 'flex', alignItems: 'center', gap: '10px', color: color.gray },
  queue: { display: 'flex', flexDirection: 'column', gap: '56px', marginTop: '32px' },
  heading: { display: 'flex', alignItems: 'baseline', gap: '12px' },
  count: { fontSize: '13px', color: color.gray },
  list: { listStyleType: 'none', margin: 0, padding: 0, marginTop: '8px' },
  // The design's row, as one link: a dot, a title, its detail lines, the status at the right and a hairline below.
  // On a phone the status goes under the details, so the name keeps the width.
  row: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr) auto',
    gridTemplateAreas: '"dot title status" ". details details"',
    columnGap: '16px',
    rowGap: '4px',
    padding: '20px 0',
    borderBottom: `1px solid ${color.hairline}`,
    color: color.ink,
    textDecorationLine: 'none',
    ':hover > span:nth-child(2) > span:first-child': { textDecorationLine: 'underline' },
    [PHONE]: { gridTemplateColumns: '10px minmax(0, 1fr)', gridTemplateAreas: '"dot title" ". details" ". status"' },
    ...createCustomFocusIndicatorStyle({
      outlineStyle: 'solid',
      outlineWidth: '2px',
      outlineColor: color.ink,
      outlineOffset: '2px',
      ...shorthands.borderRadius('16px'),
    }),
  },
  dot: { gridArea: 'dot', width: '10px', height: '10px', marginTop: '7px', ...shorthands.borderRadius('999px') },
  title: { gridArea: 'title', display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '10px' },
  status: { gridArea: 'status', fontSize: '13px', color: color.gray },
  details: { gridArea: 'details', display: 'flex', flexDirection: 'column', gap: '4px' },
  name: { fontSize: '16px', fontWeight: 500 },
  detail: { fontSize: '14px', color: color.gray },
  decide: { fontSize: '14px' },
  small: { fontSize: '13px', color: color.gray },
  block: { height: '64px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
});

export function AdjusterScreen({ onSwitch }: { onSwitch: (roleId: string) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const run = useSampleAnswers();
  const [decisions, setDecisions] = useState(0);
  // Read again after each claim the demo control checks, so the queue fills while you watch, and after a decision.
  const { data: cases, failed, error, retry } = useLoad(getCases, '', `${run.done}-${decisions}`);
  const caseId = useAddressHash();
  const listPosition = useRef(0);
  const closed = cases?.filter((line) => line.status === 'closed').length ?? 0;
  const claims = cases?.some((line) => line.group !== 'no_claim');

  // A case opens at its top, and going back returns to the same place in the list.
  useEffect(() => {
    window.scrollTo(0, caseId ? 0 : listPosition.current);
  }, [caseId]);

  return (
    <main className={page.page} aria-busy={!caseId && !cases && !failed}>
      {caseId ? (
        <CaseView key={caseId} caseId={caseId} onDecided={() => setDecisions((count) => count + 1)} />
      ) : (
        <>
          <div className={page.main}>
            <h1 className={page.title}>Your claims</h1>
            {failed ? (
              <LoadFailure error={error} message="The cases couldn’t be read." onRetry={retry} />
            ) : !cases ? (
              <Skeleton aria-label="Loading">
                {[1, 2, 3].map((block) => (
                  <SkeletonItem key={block} className={styles.block} />
                ))}
              </Skeleton>
            ) : cases.length ? (
              <>
                <p className={styles.gray}>
                  {cases.length - closed} cases are open for {cases[0].storm}.
                  {closed > 0 && ` ${closed} closed with no damage.`}
                </p>
                {run.running && (
                  <p className={styles.working} role="status">
                    <WorkingDot />
                    The demo control is checking sample claims: {run.done} of {run.total} done.
                  </p>
                )}
                {!claims && (
                  <p className={styles.gray}>Claims will appear here once their policyholders confirm damage.</p>
                )}
                <div className={styles.queue} onClick={() => (listPosition.current = window.scrollY)}>
                  {PARTS.map(({ group, title }) => (
                    <Part key={group} title={title} lines={cases.filter((line) => line.group === group)} />
                  ))}
                </div>
              </>
            ) : (
              <NoStorm onSwitch={onSwitch} />
            )}
          </div>
          <aside className={page.side}>
            <h2 className={page.section}>What the agents did</h2>
            <p className={page.empty}>Each step the agents take on your claims will appear here as they work.</p>
          </aside>
        </>
      )}
    </main>
  );
}

function NoStorm({ onSwitch }: { onSwitch: (roleId: string) => void }) {
  const styles = useStyles();
  const link = useLinkStyles();
  return (
    <>
      <p className={styles.gray}>No storm is loaded yet. The supervisor loads it, and its cases then appear here.</p>
      <button type="button" className={mergeClasses(link.source, link.button)} onClick={() => onSwitch('supervisor')}>
        Switch to the supervisor →
      </button>
    </>
  );
}

function Part({ title, lines }: { title: string; lines: CaseLine[] }) {
  const styles = useStyles();
  const page = usePageStyles();
  if (!lines.length) return null;
  return (
    <section aria-label={title}>
      <div className={styles.heading}>
        <h2 className={page.section}>{title}</h2>
        <span className={styles.count}>{lines.length}</span>
      </div>
      <ul className={styles.list}>
        {lines.map((line) => (
          <Row key={line.case_id} line={line} />
        ))}
      </ul>
    </section>
  );
}

const PAYMENT: Record<PaymentKind, string> = {
  advance: 'Living-expense advance',
  repair: 'Repair',
  limit: 'Policy limit',
  coverage: 'Coverage question',
};

/** What an adjuster can decide now, with its amounts, or what was decided. Otherwise why there's nothing yet. */
function toDecide({ group, waiting, approved, sent_back, why_no_amount }: CaseLine) {
  const paid = approved.map((p) => `${PAYMENT[p.kind].toLowerCase()} ${money(p.amount)}`).join(' and ');
  if (group === 'ready') {
    if (waiting.some((p) => p.kind === 'coverage')) return 'A coverage question for you to decide';
    const asked = waiting
      .map((p, i) => {
        const name = i ? PAYMENT[p.kind].toLowerCase() : PAYMENT[p.kind];
        return `${name}: ${p.amount ? money(p.amount) : '$0, below the deductible'}`;
      })
      .join(' and ');
    return paid ? `${asked}. Approved already: ${paid}` : asked;
  }
  if (group === 'sent_back') return `Sent back: ${sent_back}`;
  if (group === 'decided') return `Approved: ${paid}`;
  return paid ? `Approved: ${paid}. The repair is still open` : why_no_amount;
}

/** The claim's or case's state, after its number. */
function note({ group, status, imagery, simulated }: CaseLine) {
  if (status === 'closed') return 'Closed, no damage reported';
  if (group === 'no_claim') return imagery ? 'Aerial imagery received' : 'Aerial imagery not received yet';
  return simulated ? 'Claim filed, simulated answer' : 'Claim filed';
}

function Row({ line }: { line: CaseLine }) {
  const styles = useStyles();
  const decide = toDecide(line);
  return (
    <li>
      <a href={`#${line.case_id}`} className={styles.row}>
        <span
          className={styles.dot}
          style={{ backgroundColor: line.evidence ? evidenceColor(line.evidence) : 'transparent' }}
          aria-hidden="true"
        />
        <span className={styles.title}>
          <span className={styles.name}>{line.holder}</span>
          {line.urgency && <UrgencyLabel urgency={line.urgency} />}
        </span>
        {line.evidence && <span className={styles.status}>Evidence {line.evidence.toLowerCase()}</span>}
        <span className={styles.details}>
          <span className={styles.detail}>
            {line.address}, {line.town}
          </span>
          {decide && <span className={line.group === 'ready' ? styles.decide : styles.detail}>{decide}</span>}
          <span className={styles.small}>
            {line.case_id} · {note(line)}
          </span>
        </span>
      </a>
    </li>
  );
}
