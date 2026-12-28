import { makeStyles, shorthands } from '@fluentui/react-components';
import type { Case, Checklist } from './api';
import { money } from './format';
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
    textAlign: 'right',
    [PHONE]: { alignItems: 'flex-start', textAlign: 'left' },
  },
  amount: { fontSize: '56px', fontWeight: 300, letterSpacing: '-0.04em', lineHeight: '1' },
});

const READY = 'Ready for your decision';

type Panel = { eyebrow: string; title: string; why: string; note?: string; link?: Source; amount?: boolean };

/** What the panel says about a claim's checklist. Only an adjuster decides; this says what there is to decide. */
function panelFor(found: Case, list: Checklist): Panel {
  const condition = (id: string) => list.conditions.find((c) => c.id === id)!;
  const estimateLink: Source = { label: 'Estimate check, line by line', to: 'estimate' };
  const policyLink: Source = { label: 'Claims system, policy record', to: 'policy' };
  if (found.group === 'unchecked') {
    return {
      eyebrow: 'Not checked',
      title: 'No amount yet',
      why: 'The evidence agent gave no answer, so this claim couldn’t be fully checked. “What the agents did” shows what happened.',
    };
  }
  switch (list.ready_for_decision) {
    case 'advance': {
      const over = list.lines_over_price_list.length;
      const open = over
        ? `while ${over} estimate ${over === 1 ? 'line' : 'lines'} well above the price list ${over === 1 ? 'is' : 'are'} checked`
        : condition('amount_is_right').status === 'missing'
          ? 'until a repair estimate is checked'
          : 'while the repair amount is checked';
      return {
        eyebrow: READY,
        title: 'Living-expense advance',
        why: `The home can’t be lived in. The repair claim continues separately ${open}.`,
        note: `For a household of ${found.policy.household_size}.`,
        amount: true,
      };
    }
    case 'policy_limit':
      return {
        eyebrow: READY,
        title: 'Policy limit',
        why: 'The pictures show the home destroyed. The cause is the storm’s wind, which the policy covers.',
        link: policyLink,
        amount: true,
      };
    case 'full':
      return {
        eyebrow: READY,
        title: 'Repair payment',
        why: list.recommended_amount
          ? 'The contractor’s estimate, checked line by line against the price list, less the hurricane deductible.'
          : 'The contractor’s estimate comes to less than the hurricane deductible.',
        link: found.estimate ? estimateLink : undefined,
        amount: true,
      };
    case 'adjuster_review':
      return {
        eyebrow: READY,
        title: 'A coverage question',
        why: `${condition('policy_covers_it').evidence[0].detail} The rest of the evidence is complete.`,
        link: policyLink,
      };
    default:
      return {
        eyebrow: 'Not ready yet',
        title: 'No amount yet',
        why: list.why_no_amount ?? '',
        link: found.estimate && list.lines_over_price_list.length ? estimateLink : undefined,
      };
  }
}

export function DecisionPanel({ found, onShow }: { found: Case; onShow: (to: Target) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  if (found.status === 'closed') {
    return <p className={page.empty}>Closed: the policyholder reported no damage. No claim was filed.</p>;
  }
  const list = found.checklist;
  if (!list) {
    return (
      <p className={page.empty}>
        {found.status === 'open'
          ? 'The recommendation and checklist will appear here once the policyholder confirms damage and the agents check the claim.'
          : 'The recommendation and checklist will appear here once the agents have checked this claim.'}
      </p>
    );
  }
  const panel = panelFor(found, list);
  return (
    <section className={styles.panel} aria-labelledby="decision-title">
      <div className={styles.top}>
        <div className={styles.what}>
          <span className={styles.small}>{panel.eyebrow}</span>
          <h2 id="decision-title" className={styles.title}>
            {panel.title}
          </h2>
          <p className={styles.why}>{panel.why}</p>
          {panel.note && <p className={styles.small}>{panel.note}</p>}
          {panel.link && <SourceLink source={panel.link} onShow={onShow} />}
        </div>
        {panel.amount && list.recommended_amount !== null && (
          <div className={styles.amounts}>
            <span className={styles.amount}>{money(list.recommended_amount)}</span>
            <span className={styles.small}>{list.amount_source}</span>
          </div>
        )}
      </div>
      <p className={styles.small}>Only you can decide. The agents prepared this and can’t approve, deny or pay.</p>
    </section>
  );
}
