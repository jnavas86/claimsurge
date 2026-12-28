import { makeStyles, shorthands } from '@fluentui/react-components';
import type { Decided } from './api';
import { PAYMENT_WORDS } from './DecisionActions';
import { capitalized, moment, money } from './format';
import { usePageStyles } from './pageStyles';
import { color, PHONE } from './theme';

const useStyles = makeStyles({
  section: { display: 'flex', flexDirection: 'column', scrollMarginTop: '24px' },
  list: { listStyleType: 'none', margin: 0, padding: 0, marginTop: '8px' },
  // The design's row: a dot, a title, its detail lines, the status at the right and a hairline below.
  row: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr) auto',
    columnGap: '16px',
    padding: '20px 0',
    borderBottom: `1px solid ${color.hairline}`,
    [PHONE]: { gridTemplateColumns: '10px minmax(0, 1fr)' },
  },
  dot: { width: '10px', height: '10px', marginTop: '7px', ...shorthands.borderRadius('999px') },
  body: { display: 'flex', flexDirection: 'column', gap: '4px' },
  title: { fontSize: '16px', fontWeight: 500 },
  detail: { fontSize: '14px', color: color.gray },
  status: { fontSize: '13px', color: color.gray, [PHONE]: { gridColumnStart: 2, marginTop: '4px' } },
});

function title({ kind, outcome, amount, recommended_amount }: Decided) {
  const what = capitalized(PAYMENT_WORDS[kind]);
  if (outcome === 'sent back') return what;
  const changed = recommended_amount !== null && amount !== recommended_amount;
  return `${what}, ${money(amount)}${changed ? `, changed from ${money(recommended_amount)}` : ''}`;
}

function paymentNote({ outcome, amount, payment_requested }: Decided) {
  if (outcome !== 'approved') return '';
  if (!amount) return '. Nothing to pay.';
  return payment_requested ? '. Payment requested in the claims system.' : '. Payment not requested yet.';
}

/** What an adjuster has decided on this claim, from the claims system. */
export function Decisions({ decisions }: { decisions: Decided[] }) {
  const styles = useStyles();
  const page = usePageStyles();
  if (!decisions.length) return null;
  return (
    <section id="record-decisions" tabIndex={-1} className={styles.section} aria-labelledby="decisions-title">
      <h2 id="decisions-title" className={page.section}>
        Decisions
      </h2>
      <ul className={styles.list}>
        {decisions.map((decision) => (
          <li key={decision.id} className={styles.row}>
            <span
              className={styles.dot}
              style={{ backgroundColor: decision.outcome === 'approved' ? color.green : color.amber }}
              aria-hidden="true"
            />
            <div className={styles.body}>
              <span className={styles.title}>{title(decision)}</span>
              <span className={styles.detail}>
                {decision.decided_by}, {moment(decision.decided_at)}
                {paymentNote(decision)}
              </span>
              {decision.reason && <span className={styles.detail}>“{decision.reason}”</span>}
            </div>
            <span className={styles.status}>{capitalized(decision.outcome)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
