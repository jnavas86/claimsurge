import { Button, createCustomFocusIndicatorStyle, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useEffect, useRef, useState } from 'react';
import { getCases, openPrepared, type CaseLine, type PaymentKind, type Urgency } from './api';
import { BatchApproval, inBatch } from './BatchApproval';
import { useButtonStyles } from './buttons';
import { CaseView } from './CaseView';
import { type Count, COUNTS, Counts } from './Counts';
import { DaysLeft, DeadlineNote } from './Deadline';
import { day, moment, money } from './format';
import { evidenceColor, ReviewMark, UrgencyLabel, WorkingDot } from './labels';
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
const URGENCY: Urgency[] = ['Destroyed', 'Unlivable', 'Standard'];
// Claims with no clock running go last. The sort keeps the queue's order among those with the same number.
const daysFirst = (line: CaseLine) => line.days_left ?? Number.MAX_SAFE_INTEGER;
// Only the first letter, so a name such as SIU keeps its capitals.
const lowerFirst = (words: string) => words.charAt(0).toLowerCase() + words.slice(1);

/** What the four numbers leave out, so the line above them adds up, and how many claims an SIU review is open on. */
function leftOut(cases: CaseLine[]) {
  const open = (line: CaseLine) => line.siu_review?.status === 'open';
  const out = cases.filter((line) => line.status !== 'closed' && !line.count);
  const held = out.filter(open).length;
  const notReady = out.length - held;
  const counted = cases.filter((line) => line.count).length;
  let words = '';
  if (held && notReady) words = `${out.length} are ${notReady} not ready yet and ${held} on hold for SIU review`;
  else if (held) words = held === 1 ? '1 is a claim on hold for SIU review' : `${held} are claims on hold for SIU review`;
  else if (notReady === 1) words = '1 is a claim that isn’t ready yet';
  else if (notReady) words = `${notReady} are claims that aren’t ready yet`;
  const reviews = cases.filter(open).length;
  return (
    (words ? ` The numbers below cover ${counted}; the other ${words}.` : '') +
    (reviews ? ` ${reviews} ${reviews === 1 ? 'claim has' : 'claims have'} an SIU review open.` : '')
  );
}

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
  status: {
    gridArea: 'status',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-end',
    gap: '4px',
    fontSize: '13px',
    color: color.gray,
    [PHONE]: { alignItems: 'flex-start' },
  },
  details: { gridArea: 'details', display: 'flex', flexDirection: 'column', gap: '4px' },
  name: { fontSize: '16px', fontWeight: 500 },
  detail: { fontSize: '14px', color: color.gray },
  decide: { fontSize: '14px' },
  small: { fontSize: '13px', color: color.gray },
  block: { height: '64px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
  // A line of its own above the claim: the decision view under it stays as it is.
  note: { flexBasis: '100%', fontSize: '13px', color: color.gray },
  // The days left and how to sort by them, above the list.
  deadline: { display: 'flex', flexDirection: 'column', gap: '16px', marginTop: '32px' },
  sort: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px', fontSize: '13px', color: color.gray },
  unsorted: {
    backgroundColor: 'transparent',
    color: color.gray,
    ':hover': { backgroundColor: color.soft, color: color.ink },
    ':hover:active': { backgroundColor: color.soft, color: color.ink },
  },
  prepared: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '8px', marginTop: '48px' },
  offers: { listStyleType: 'none', margin: 0, padding: 0, alignSelf: 'stretch' },
  offer: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: '16px',
    padding: '16px 0',
    borderBottom: `1px solid ${color.hairline}`,
  },
});

export function AdjusterScreen({ onSwitch }: { onSwitch: (roleId: string) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const run = useSampleAnswers();
  const [changes, setChanges] = useState(0);
  // Read again after each claim the demo control checks, so the queue fills while you watch, and after a decision
  // or a claim prepared earlier is opened.
  const { data: cases, failed, error, retry } = useLoad(getCases, '', `${run.done}-${changes}`);
  const caseId = useAddressHash();
  const listPosition = useRef(0);
  const closed = cases?.filter((line) => line.status === 'closed').length ?? 0;
  const claims = cases?.some((line) => line.group !== 'no_claim');
  const open = cases?.find((line) => line.case_id === caseId);
  // The most urgent first, as in the queue.
  const offered = (cases?.filter((line) => line.prepared_version) ?? []).sort(
    (a, b) => URGENCY.indexOf(a.prepared_version!.urgency!) - URGENCY.indexOf(b.prepared_version!.urgency!),
  );
  const changed = () => setChanges((count) => count + 1);
  // What the adjuster chose to see, kept while she opens a claim and comes back.
  const [filter, setFilter] = useState<Count | null>(null);
  const [byDays, setByDays] = useState(false);
  const [batchOpen, setBatchOpen] = useState(false);
  const [removed, setRemoved] = useState<Set<string>>(new Set());
  const [batchResult, setBatchResult] = useState<string | null>(null);
  const together = cases?.filter(inBatch) ?? [];
  const shown = (filter ? cases?.filter((line) => line.count === filter) : cases) ?? [];
  const clocks = cases?.some((line) => line.days_left !== null);
  // The four numbers leave out claims that aren't ready and have nothing open with the policyholder.
  const openCases = (cases?.length ?? 0) - closed;

  // A case opens at its top, and going back returns to the same place in the list.
  useEffect(() => {
    window.scrollTo(0, caseId ? 0 : listPosition.current);
  }, [caseId]);

  return (
    <main className={page.page} aria-busy={!caseId && !cases && !failed}>
      {caseId ? (
        <>
          {open?.prepared_earlier && (
            <p className={styles.note}>
              Prepared earlier: the same agents worked this claim on {moment(open.prepared_earlier)}, before this demo.
            </p>
          )}
          <CaseView key={caseId} caseId={caseId} onDecided={changed} />
        </>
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
                  {openCases} cases are open for {cases[0].storm}.{leftOut(cases)}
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
                <Counts lines={cases} selected={filter} onSelect={setFilter} />
                {(!filter || filter === 'ready') && (together.length > 0 || batchResult) && (
                  <BatchApproval
                    lines={together}
                    open={batchOpen}
                    onOpen={setBatchOpen}
                    removed={removed}
                    onRemove={(caseId, out) =>
                      setRemoved((old) => new Set(out ? [...old, caseId] : [...old].filter((id) => id !== caseId)))
                    }
                    result={batchResult}
                    onResult={(result) => {
                      setBatchResult(result);
                      changed();
                    }}
                  />
                )}
                {clocks && (
                  <div className={styles.deadline}>
                    <p className={styles.gray}>
                      Notice dates on simulated claims are made up, as if the policyholder told the insurer earlier, to
                      show how the deadline works.
                    </p>
                    <SortBy byDays={byDays} onChange={setByDays} />
                  </div>
                )}
                <div className={styles.queue} onClick={() => (listPosition.current = window.scrollY)}>
                  {byDays ? (
                    <Part title="Fewest days left first" lines={[...shown].sort((a, b) => daysFirst(a) - daysFirst(b))} />
                  ) : (
                    PARTS.map(({ group, title }) => (
                      <Part key={group} title={title} lines={shown.filter((line) => line.group === group)} />
                    ))
                  )}
                  {filter && !shown.length && (
                    <p className={styles.gray}>{COUNTS.find(({ count }) => count === filter)!.nothing}</p>
                  )}
                </div>
              </>
            ) : (
              <NoStorm onSwitch={onSwitch} />
            )}
          </div>
          <aside className={page.side}>
            <h2 className={page.section}>Claim history</h2>
            <p className={page.empty}>
              Open a claim to see everything that has happened on it, and new steps as they happen.
            </p>
            {clocks && <DeadlineNote />}
            {offered.length > 0 && <Prepared lines={offered} onOpened={changed} />}
          </aside>
        </>
      )}
    </main>
  );
}

/** Claims the same agents worked before the demo, for when a live run is slow or fails. */
function Prepared({ lines, onOpened }: { lines: CaseLine[]; onOpened: () => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const button = useButtonStyles();
  const [opening, setOpening] = useState('');
  const [failed, setFailed] = useState(false);

  async function open(caseId: string) {
    if (opening) return;
    setOpening(caseId);
    setFailed(false);
    try {
      await openPrepared(caseId);
      window.location.hash = caseId;
    } catch {
      setFailed(true);
    }
    onOpened();
    setOpening('');
  }

  return (
    <section className={styles.prepared} aria-labelledby="prepared-title">
      <h2 id="prepared-title" className={page.section}>
        Claims prepared earlier
      </h2>
      <p className={styles.gray}>The same agents worked these before the demo. Open one if a live run is slow or fails.</p>
      <ul className={styles.offers}>
        {lines.map((line) => {
          const { urgency, waiting } = line.prepared_version!;
          return (
            <li key={line.case_id} className={styles.offer}>
              <span className={styles.details}>
                <span className={styles.title}>
                  <span className={styles.name}>{line.holder}</span>
                  {urgency && <UrgencyLabel urgency={urgency} />}
                </span>
                <span className={styles.decide}>
                  {toDecide({
                    group: 'ready',
                    waiting,
                    approved: [],
                    sent_back: null,
                    why_no_amount: null,
                    siu_review: null,
                    advance_picture: null,
                  })}
                </span>
                <span className={styles.small}>{line.case_id}</span>
              </span>
              <Button
                className={mergeClasses(button.pill, button.secondary)}
                onClick={() => open(line.case_id)}
                disabledFocusable={opening !== ''}
                aria-label={`Open ${line.holder}’s prepared claim`}
              >
                {opening === line.case_id ? 'Opening…' : 'Open'}
              </Button>
            </li>
          );
        })}
      </ul>
      {failed && <p role="alert">That didn’t work. Try again.</p>}
    </section>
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

/** What an adjuster can decide now, with its amounts, or what was decided. Otherwise why there's nothing yet. A repair
 * an SIU review holds says so. */
function toDecide({
  group,
  waiting,
  approved,
  sent_back,
  why_no_amount,
  siu_review,
  advance_picture,
}: Pick<CaseLine, 'group' | 'waiting' | 'approved' | 'sent_back' | 'why_no_amount' | 'siu_review' | 'advance_picture'>) {
  const paid = approved.map((p) => `${PAYMENT[p.kind].toLowerCase()} ${money(p.amount)}`).join(' and ');
  const held =
    siu_review?.status === 'open' && !approved.some((p) => p.kind === 'repair' || p.kind === 'limit')
      ? 'The repair is on hold for SIU review'
      : '';
  if (group === 'ready') {
    if (waiting.some((p) => p.kind === 'coverage')) return 'A coverage question for you to decide';
    const asked = waiting
      .map((p, i) => {
        const name = i ? PAYMENT[p.kind].toLowerCase() : PAYMENT[p.kind];
        return `${name}: ${p.amount ? money(p.amount) : '$0, below the deductible'}`;
      })
      .join(' and ');
    const said = paid ? `${asked}. Approved already: ${paid}` : asked;
    return held ? `${said}. ${held}` : said;
  }
  if (group === 'sent_back') return `Sent back: ${sent_back}`;
  if (group === 'decided') return `Approved: ${paid}`;
  if (held) return paid ? `Approved: ${paid}. ${held}` : held;
  if (!paid) return why_no_amount;
  const advanceOpen = advance_picture === 'needed' && approved.some((p) => p.kind === 'repair' || p.kind === 'limit');
  return `Approved: ${paid}. The ${advanceOpen ? 'advance' : 'repair'} is still open`;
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
  // Why a waiting advance can't go in a batch.
  const failed = line.advance?.checks.filter((check) => !check.passed) ?? [];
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
          {line.prepared_earlier && <span className={styles.small}>Prepared earlier</span>}
        </span>
        {(line.evidence || line.days_left !== null || line.siu_review) && (
          <span className={styles.status}>
            {line.evidence && (
              <span>
                Evidence {line.evidence.toLowerCase()}
                {line.evidence_note && ` · ${line.evidence_note}`}
              </span>
            )}
            {line.days_left !== null && <DaysLeft days={line.days_left} />}
            {line.siu_review && <ReviewMark review={line.siu_review} />}
          </span>
        )}
        <span className={styles.details}>
          <span className={styles.detail}>
            {line.address}, {line.town}
          </span>
          {decide && <span className={line.group === 'ready' ? styles.decide : styles.detail}>{decide}</span>}
          {failed.length > 0 && (
            <span className={styles.detail}>
              Advance for individual review. Failed:{' '}
              {failed.map((check) => `${lowerFirst(check.title)} (${check.detail})`).join('; ')}
            </span>
          )}
          <span className={styles.small}>
            {line.case_id} · {note(line)}
            {line.notice_day && ` · Notice ${day(line.notice_day)}${line.notice_made_up ? ', made up' : ''}`}
          </span>
        </span>
      </a>
    </li>
  );
}

/** The queue's own order, by urgency and then by days left, or the fewest days left first whatever the urgency. */
function SortBy({ byDays, onChange }: { byDays: boolean; onChange: (byDays: boolean) => void }) {
  const styles = useStyles();
  const button = useButtonStyles();
  return (
    <div className={styles.sort} role="group" aria-labelledby="sort-by">
      <span id="sort-by">Sort by</span>
      <Button
        className={mergeClasses(button.pill, button.secondary, byDays && styles.unsorted)}
        aria-pressed={!byDays}
        onClick={() => onChange(false)}
      >
        Queue order
      </Button>
      <Button
        className={mergeClasses(button.pill, button.secondary, !byDays && styles.unsorted)}
        aria-pressed={byDays}
        onClick={() => onChange(true)}
      >
        Days left
      </Button>
    </div>
  );
}
