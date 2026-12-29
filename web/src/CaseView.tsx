import { makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useState } from 'react';
import { getCase, type Case } from './api';
import { Assistant, AssistantLoading } from './Assistant';
import { ClaimHistory, HistoryLoading } from './ClaimHistory';
import { useDecisionClock } from './decisionClock';
import { DecisionPanel } from './DecisionPanel';
import { EvidenceRecords } from './EvidenceRecords';
import { EvidenceStatus, ReviewMark, UrgencyLabel } from './labels';
import { useLinkStyles } from './links';
import { LoadFailure } from './LoadFailure';
import { usePageStyles } from './pageStyles';
import type { Target } from './sources';
import { color, PHONE } from './theme';
import { useAgentProgress } from './useAgentProgress';
import { useLoad } from './useLoad';
import { WhatMustBeTrue } from './WhatMustBeTrue';

const useStyles = makeStyles({
  column: { gap: '56px' },
  // The second column: the assistant's card, then the claim's history.
  aside: { gap: '56px' },
  top: { display: 'flex', flexDirection: 'column', gap: '28px' },
  heading: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px' },
  // The way back sits in the space above the page, so the claim starts where the design puts it.
  back: { marginTop: '-40px', marginBottom: '-12px' },
  numbers: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px', fontSize: '13px', color: color.gray },
  gray: { color: color.gray },
  marks: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', columnGap: '20px', fontSize: '13px' },
  // Loading blocks in the shape of the claim.
  loading: { display: 'flex', flexDirection: 'column', gap: '16px' },
  chip: { width: 'min(280px, 100%)', height: '22px', ...shorthands.borderRadius('999px') },
  name: { width: 'min(320px, 100%)', height: '44px', ...shorthands.borderRadius('16px') },
  address: { width: 'min(380px, 100%)', height: '23px', ...shorthands.borderRadius('999px') },
  panel: { height: '240px', marginTop: '12px', marginBottom: '40px', ...shorthands.borderRadius('20px') },
  row: { height: '72px', ...shorthands.borderRadius('16px') },
  squares: {
    display: 'grid',
    gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
    gap: '16px',
    marginTop: '40px',
    [PHONE]: { gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' },
  },
  square: { width: '100%', height: 'auto', aspectRatio: '1', ...shorthands.borderRadius('16px') },
});

// The places a source link opens: the records that fold open.
const RECORDS: Target[] = ['policy', 'storm', 'estimate', 'messages', 'statement', 'files'];

/** The adjuster's decision view: what there is to decide, what must be true, the evidence with its sources, the
 * assistant and the claim's history. Only the decision panel decides anything. */
export function CaseView({ caseId, onDecided }: { caseId: string; onDecided: () => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const { data: found, failed, error, retry, setData } = useLoad(() => getCase(caseId), caseId);
  useDecisionClock(found); // times the adjuster on this claim, for the results view
  const [open, setOpen] = useState<Target[]>([]);
  useAgentProgress(found, setData, reload);

  /** After a decision, or a refused one: the claim as it now stands, and the list behind it read again. */
  async function reload() {
    onDecided();
    setData(await getCase(caseId));
  }

  /** A source link: opens the record it names, and takes you there. */
  function show(to: Target) {
    const record = RECORDS.includes(to);
    if (record) setOpen((now) => (now.includes(to) ? now : [...now, to]));
    requestAnimationFrame(() => {
      const place = document.getElementById(`record-${to}`);
      place?.scrollIntoView();
      (record ? place?.querySelector('button') : place)?.focus({ preventScroll: true });
    });
  }

  /** After a question: the claim as it now stands, and the list behind it read again if something was asked for. */
  function answered(next: Case, changed: boolean) {
    setData(next);
    if (changed) onDecided();
  }

  return (
    <>
      <div className={mergeClasses(page.main, styles.column)} aria-busy={!found && !failed}>
        <div className={styles.top}>
          <div className={styles.heading}>
            <a href="#" className={mergeClasses(link.source, styles.back)}>
              ← Your claims
            </a>
            {found && <Heading found={found} />}
          </div>
          {failed ? (
            <LoadFailure error={error} message={`Case ${caseId} couldn’t be read.`} onRetry={retry} />
          ) : !found ? (
            <Loading />
          ) : (
            <DecisionPanel found={found} onShow={show} onChange={reload} />
          )}
        </div>
        {found && (
          <>
            {found.checklist && found.status !== 'closed' && (
              <WhatMustBeTrue found={found} list={found.checklist} onShow={show} />
            )}
            <EvidenceRecords found={found} open={open} onToggle={setOpen} />
          </>
        )}
      </div>
      {!failed && (
        <aside className={mergeClasses(page.side, styles.aside)}>
          {found ? (
            <>
              <Assistant key={found.case_id} found={found} onShow={show} onAnswer={answered} />
              <ClaimHistory found={found} />
            </>
          ) : (
            <>
              <AssistantLoading />
              <HistoryLoading />
            </>
          )}
        </aside>
      )}
    </>
  );
}

function Heading({ found }: { found: Case }) {
  const styles = useStyles();
  const page = usePageStyles();
  const policy = found.policy;
  return (
    <>
      <div className={styles.numbers}>
        {found.urgency && <UrgencyLabel urgency={found.urgency} />}
        {/* The chip stands apart by itself; a standard claim's plain word needs the dot. */}
        {found.urgency === 'Standard' && <span aria-hidden="true">·</span>}
        <span>
          {found.status === 'filed' ? 'Claim' : 'Case'} {found.case_id} · Policy {found.policy_id}
        </span>
      </div>
      <h1 className={page.title}>{policy.holder}</h1>
      <p className={styles.gray}>
        {policy.address}, {policy.town}, Florida
      </p>
      {(found.evidence || found.answer?.simulated || found.siu_review) && (
        <div className={styles.marks}>
          {found.evidence && <EvidenceStatus evidence={found.evidence} note={found.evidence_note} />}
          {found.siu_review && <ReviewMark review={found.siu_review} />}
          {found.answer?.simulated && <p className={styles.gray}>Simulated answer, played by the demo control.</p>}
        </div>
      )}
    </>
  );
}

function Loading() {
  const styles = useStyles();
  return (
    <Skeleton aria-label="Loading" className={styles.loading}>
      <SkeletonItem className={styles.chip} />
      <SkeletonItem className={styles.name} />
      <SkeletonItem className={styles.address} />
      <SkeletonItem className={styles.panel} />
      <SkeletonItem className={styles.row} />
      <SkeletonItem className={styles.row} />
      <SkeletonItem className={styles.row} />
      <div className={styles.squares}>
        {[1, 2, 3, 4].map((square) => (
          <SkeletonItem key={square} className={styles.square} />
        ))}
      </div>
    </Skeleton>
  );
}
