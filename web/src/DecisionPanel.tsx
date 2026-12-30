import { makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import { useRef, useState } from 'react';
import type { Case, Checklist, Payment } from './api';
import { DecisionActions } from './DecisionActions';
import { floridaDay, money } from './format';
import { WorkingDot } from './labels';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { SourceLink, type Source, type Target } from './sources';
import { color, PHONE } from './theme';

const useStyles = makeStyles({
  // design.md's panel: soft gray, once per screen, for what matters most.
  panel: {
    display: 'flex',
    flexDirection: 'column',
    gap: '28px',
    padding: '32px',
    backgroundColor: color.soft,
    scrollMarginTop: '24px',
    ...shorthands.borderRadius('20px'),
    [PHONE]: { padding: '24px' },
  },
  top: { display: 'flex', flexWrap: 'wrap', gap: '24px', justifyContent: 'space-between', alignItems: 'flex-end' },
  what: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '8px', flex: '1 1 300px' },
  small: { fontSize: '13px', color: color.gray },
  title: { fontSize: '22px', fontWeight: 500, letterSpacing: '-0.01em', lineHeight: '1.25' },
  why: { color: color.gray },
  amounts: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-end',
    gap: '6px',
    maxWidth: '300px',
    marginLeft: 'auto', // stays at the right when it wraps, as beside the tour's panel
    textAlign: 'right',
    [PHONE]: { alignItems: 'flex-start', marginLeft: 0, textAlign: 'left' },
  },
  amount: { fontSize: '56px', fontWeight: 300, letterSpacing: '-0.04em', lineHeight: '1' },
  held: { color: color.gray },
  // What the adjuster just did: a status is a dot and words in gray. Empty, it takes no space in the panel.
  announce: { ':empty': { position: 'absolute' } },
  done: { display: 'flex', alignItems: 'baseline', gap: '10px', fontSize: '13px', color: color.gray },
  problem: { display: 'flex', alignItems: 'baseline', gap: '10px' },
  dot: { flexShrink: 0, width: '10px', height: '10px', ...shorthands.borderRadius('999px') },
  claims: { marginTop: '-12px', marginBottom: '-12px' },
  // The agents are working: a pulsing dot and a few words. Where the log sits below, a way down to it, under the words.
  working: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr)',
    alignItems: 'center',
    justifyItems: 'start',
    columnGap: '10px',
    fontSize: '13px',
    color: color.gray,
  },
  seeSteps: { gridColumnStart: '2', marginBottom: '-12px', '@media (min-width: 1120px)': { display: 'none' } },
});

const READY = 'Ready for your decision';

type Card = { eyebrow?: string; title: string; why: string; warning?: string; note?: string; link?: Source };

/** The payment to decide now: the first one waiting, the fast payment first, else the first one sent back, else the
 * one an SIU review holds. */
const upNext = (payments: Payment[]) =>
  payments.find((p) => p.state === 'waiting' || p.state === 'unpaid') ??
  payments.find((p) => p.state === 'sent_back') ??
  payments.find((p) => p.state === 'held');

/** Why the repair claim is still open. */
function repairOpen(list: Checklist) {
  const over = list.lines_over_price_list.length;
  if (over) {
    return `while ${over} estimate ${over === 1 ? 'line' : 'lines'} well above the price list ${over === 1 ? 'is' : 'are'} checked`;
  }
  return list.conditions.find((c) => c.id === 'amount_is_right')!.status === 'missing'
    ? 'until a repair estimate is checked'
    : 'while the repair amount is checked';
}

/** What the panel says about a claim's checklist and decisions. Only an adjuster decides; this says what there is. */
function cardFor(found: Case, list: Checklist, payment: Payment | undefined): Card {
  const condition = (id: string) => list.conditions.find((c) => c.id === id)!;
  const estimateLink: Source = { label: 'Estimate check, line by line', to: 'estimate' };
  const policyLink: Source = { label: 'Claims system, policy record', to: 'policy' };
  if (found.group === 'unchecked') {
    if (found.working) {
      // The line above the card already says the agents are working.
      return { title: 'No amount yet', why: 'The recommendation appears here when the agents finish.' };
    }
    return {
      eyebrow: 'Not checked',
      title: 'No amount yet',
      why: 'The evidence agent gave no answer, so this claim couldn’t be fully checked. “Claim history” shows what happened.',
    };
  }
  if (!payment) {
    const approved = found.decisions.filter((d) => d.outcome === 'approved');
    if (approved.some((d) => d.kind === 'repair' || d.kind === 'limit')) {
      if (list.advance_picture === 'needed' && !approved.some((d) => d.kind === 'advance')) {
        const first = found.policy.holder.split(' ')[0];
        return {
          eyebrow: 'Repair approved',
          title: 'The advance is still open',
          why: `It waits on a photo from ${first} that shows why the home can’t be lived in.`,
        };
      }
      return { eyebrow: 'Decided', title: 'Nothing left to decide', why: 'Your decisions are in the claims system.' };
    }
    if (approved.length) {
      return {
        eyebrow: 'Advance approved',
        title: 'The repair is still open',
        why: `The repair claim continues separately ${repairOpen(list)}.`,
      };
    }
    return {
      eyebrow: 'Not ready yet',
      title: 'No amount yet',
      why: list.why_no_amount ?? '',
      link: found.estimate && list.lines_over_price_list.length ? estimateLink : undefined,
    };
  }
  // An SIU review holds the repair estimate, or has confirmed its finding on it.
  const review = found.siu_review;
  if (payment.kind === 'repair' && payment.state === 'held' && review) {
    return {
      eyebrow: 'On hold',
      title: 'Repair payment',
      why: `An SIU review is open, due ${floridaDay(review.due_at)}. The estimate this payment relies on is on hold until it ends.`,
      note: review.evidence,
      link: estimateLink,
    };
  }
  if (payment.kind === 'repair' && payment.state === 'waiting' && review?.status === 'confirmed') {
    return {
      eyebrow: 'SIU finding confirmed',
      title: 'Repair payment',
      why: `The SIU confirmed its finding: “${review.outcome?.finding}” Change the amount to what other evidence supports, or send it back.`,
      link: estimateLink,
    };
  }
  const eyebrow =
    payment.state === 'sent_back'
      ? 'Sent back'
      : payment.state === 'unpaid'
        ? 'Approved, but the payment request didn’t get through'
        : READY;
  switch (payment.kind) {
    case 'advance': {
      const repair = found.payments.find((p) => p.kind === 'repair');
      const rest =
        repair?.state === 'held'
          ? 'The repair is on hold for SIU review. This advance doesn’t rely on the held estimate.'
          : !repair
            ? `The repair claim continues separately ${repairOpen(list)}.`
            : repair.state === 'approved'
              ? 'The repair payment is already approved.'
              : `The repair payment of ${money(repair.amount!)} is a separate decision.`;
      return {
        eyebrow,
        title: 'Living-expense advance',
        why: payment.warning
          ? `${found.policy.holder.split(' ')[0]} says the home can’t be lived in. ${rest}`
          : `The home can’t be lived in. ${rest}`,
        warning: payment.warning,
        note: `For a household of ${found.policy.household_size}.`,
      };
    }
    case 'limit':
      return {
        eyebrow,
        title: 'Policy limit',
        why: 'The pictures show the home destroyed. The cause is the storm’s wind, which the policy covers.',
        link: policyLink,
      };
    case 'repair':
      return {
        eyebrow,
        title: 'Repair payment',
        why: payment.amount
          ? 'The contractor’s estimate, checked line by line against the price list, less the hurricane deductible.'
          : 'The contractor’s estimate comes to less than the hurricane deductible.',
        note: list.why_no_advance ?? undefined,
        link: found.estimate ? estimateLink : undefined,
      };
    case 'coverage':
      return {
        eyebrow,
        title: 'A coverage question',
        why: `${condition('policy_covers_it').evidence[0].detail} The rest of the evidence is complete.`,
        link: policyLink,
      };
  }
}

export function DecisionPanel({
  found,
  onShow,
  onChange,
}: {
  found: Case;
  onShow: (to: Target) => void;
  onChange: () => Promise<void>; // reads the claim again
}) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const [done, setDone] = useState<{ said: string; dot: string }>();
  const [problem, setProblem] = useState('');
  const title = useRef<HTMLHeadingElement>(null);
  if (found.status === 'closed') {
    return <p className={page.empty}>Closed: the policyholder reported no damage. No claim was filed.</p>;
  }

  /** Down to the log, where it sits below on a narrow screen. */
  function seeSteps() {
    const log = document.getElementById('log-title');
    log?.scrollIntoView();
    log?.focus({ preventScroll: true });
  }

  const working = found.working && (
    <p className={styles.working}>
      <WorkingDot />
      <span>The agents are working on this claim.</span>
      <button type="button" className={mergeClasses(link.source, link.button, styles.seeSteps)} onClick={seeSteps}>
        See the steps below
      </button>
    </p>
  );
  const list = found.checklist;
  if (!list) {
    return (
      <>
        {working}
        <p className={page.empty}>
          {found.status === 'open'
            ? 'The recommendation and checklist will appear here once the policyholder confirms damage and the agents check the claim.'
            : 'The recommendation and checklist will appear here once the agents have checked this claim.'}
        </p>
      </>
    );
  }
  const payment = found.group === 'unchecked' ? undefined : upNext(found.payments);
  const card = cardFor(found, list, payment);
  const sentBack =
    payment?.state === 'sent_back' &&
    [...found.decisions].reverse().find((d) => d.kind === payment.kind && d.outcome === 'sent back');

  /** Says what was done, reads the claim again and moves to what's left. */
  async function decided(said: string, sentBack: boolean) {
    const dot = sentBack ? color.amber : color.green;
    setDone({ said, dot });
    try {
      await onChange();
    } catch {
      setDone({ said: `${said} Reload the page to see it.`, dot });
    }
    title.current?.focus();
  }

  /** Says why not. The claim may have moved on since it was read, so it's read again. */
  function refused(why: string) {
    setProblem(why);
    if (why) {
      setDone(undefined);
      onChange().catch(() => undefined);
    }
  }

  return (
    <section id="record-decision" tabIndex={-1} className={styles.panel} aria-labelledby="decision-title">
      {/* Always there, so a screen reader hears what appears in it. */}
      <div role="status" className={styles.announce}>
        {done && (
          <p className={styles.done}>
            <span className={styles.dot} style={{ backgroundColor: done.dot }} aria-hidden="true" />
            <span>
              {done.said}{' '}
              <a href="/claims-system" target="_blank" rel="noreferrer" className={mergeClasses(link.source, styles.claims)}>
                Open the claims system →
              </a>
            </span>
          </p>
        )}
      </div>
      {working}
      <div className={styles.top}>
        <div className={styles.what}>
          {card.eyebrow && <span className={styles.small}>{card.eyebrow}</span>}
          <h2 id="decision-title" ref={title} tabIndex={-1} className={styles.title}>
            {card.title}
          </h2>
          <p className={styles.why}>{card.why}</p>
          {card.warning && (
            <p className={styles.problem}>
              <span className={styles.dot} style={{ backgroundColor: color.amber }} aria-hidden="true" />
              <span>{card.warning}</span>
            </p>
          )}
          {sentBack && (
            <p className={styles.small}>
              Sent back by {sentBack.decided_by}: “{sentBack.reason}”
            </p>
          )}
          {card.note && <p className={styles.small}>{card.note}</p>}
          {payment?.rule && <p className={styles.small}>Rule: {payment.rule}</p>}
          {card.link && <SourceLink source={card.link} onShow={onShow} />}
        </div>
        {payment && payment.amount !== null && (
          <div className={styles.amounts}>
            <span className={mergeClasses(styles.amount, payment.state === 'held' && styles.held)}>
              {money(payment.amount)}
            </span>
            <span className={styles.small}>{payment.state === 'held' ? 'On hold, not for approval' : payment.source}</span>
          </div>
        )}
      </div>
      {payment && payment.state !== 'held' && (
        <DecisionActions
          key={`${payment.kind}-${payment.state}`}
          found={found}
          payment={payment}
          changeOnly={payment.kind === 'repair' && found.siu_review?.status === 'confirmed'}
          onDecided={decided}
          onRefused={refused}
        />
      )}
      {problem && (
        <p className={styles.problem} role="alert">
          <span className={styles.dot} style={{ backgroundColor: color.red }} aria-hidden="true" />
          {problem}
        </p>
      )}
      <p className={styles.small}>Only you can decide. The agents prepared this and can’t approve, deny or pay.</p>
    </section>
  );
}
