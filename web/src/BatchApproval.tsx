import { Button, makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import { useRef, useState } from 'react';
import { approveBatch, type CaseLine, Refused } from './api';
import { useButtonStyles } from './buttons';
import { DaysLeft } from './Deadline';
import { money } from './format';
import { UrgencyLabel } from './labels';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { color, PHONE } from './theme';

/** A claim whose waiting advance passes every check, so it can go in a batch. */
export type Offered = CaseLine & { advance: NonNullable<CaseLine['advance']> };

export const inBatch = (line: CaseLine): line is Offered => !!line.advance?.checks.every((check) => check.passed);

const useStyles = makeStyles({
  batch: { display: 'flex', flexDirection: 'column', alignItems: 'stretch', gap: '8px', marginTop: '32px' },
  heading: { display: 'flex', alignItems: 'baseline', gap: '12px' },
  count: { fontSize: '13px', color: color.gray },
  gray: { color: color.gray },
  review: { alignSelf: 'flex-start' },
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  item: { display: 'flex', flexDirection: 'column', gap: '8px', padding: '20px 0', borderBottom: `1px solid ${color.hairline}` },
  top: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '10px' },
  name: { fontSize: '16px', fontWeight: 500 },
  amount: { marginLeft: 'auto', fontSize: '22px', fontWeight: 500, letterSpacing: '-0.01em', fontVariantNumeric: 'tabular-nums' },
  small: { display: 'flex', flexWrap: 'wrap', columnGap: '16px', fontSize: '13px', color: color.gray },
  checks: {
    display: 'flex',
    flexWrap: 'wrap',
    columnGap: '16px',
    rowGap: '4px',
    listStyleType: 'none',
    margin: 0,
    padding: 0,
    fontSize: '13px',
    color: color.gray,
    [PHONE]: { flexDirection: 'column' },
  },
  check: { display: 'inline-flex', alignItems: 'center', gap: '8px' },
  dot: { flexShrink: 0, width: '10px', height: '10px', ...shorthands.borderRadius('999px'), backgroundColor: color.green },
  unsure: { backgroundColor: color.amber },
  hidden: { position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clipPath: 'inset(50%)' },
  actions: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '16px' },
  removed: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: '16px', color: color.gray },
  decide: { display: 'flex', flexWrap: 'wrap', gap: '8px', marginTop: '16px' },
});

/** The advances the adjuster can approve together. They're listed only once she opens the batch: she sees each with
 * its checks, can open or remove any, and approves the rest as her own decisions. */
export function BatchApproval({
  lines,
  open,
  onOpen,
  removed,
  onRemove,
  result,
  onResult,
}: {
  lines: Offered[];
  open: boolean;
  onOpen: (open: boolean) => void;
  removed: Set<string>;
  onRemove: (caseId: string, removed: boolean) => void;
  result: string | null; // what the last approval did
  onResult: (result: string | null) => void; // and the list is read again
}) {
  const styles = useStyles();
  const page = usePageStyles();
  const button = useButtonStyles();
  const link = useLinkStyles();
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState('');
  // A button that replaces itself leaves keyboard focus somewhere: the item just removed or added back keeps it,
  // and otherwise the heading takes it.
  const heading = useRef<HTMLHeadingElement>(null);
  const [toggled, setToggled] = useState('');
  const toggle = (caseId: string, out: boolean) => {
    setToggled(caseId);
    onRemove(caseId, out);
  };
  const show = (shown: boolean) => {
    setToggled('');
    onOpen(shown);
    heading.current?.focus();
  };
  const kept = lines.filter((line) => !removed.has(line.case_id));
  const total = kept.reduce((sum, line) => sum + line.advance.amount, 0);
  const advances = (count: number) => `${count} ${count === 1 ? 'advance' : 'advances'}`;

  async function approve() {
    if (sending || !kept.length) return;
    setSending(true);
    setProblem('');
    try {
      await approveBatch(kept.map((line) => ({ case_id: line.case_id, amount: line.advance.amount })));
      onResult(`${advances(kept.length)} approved as your decisions, ${money(total)} in all.`);
      show(false); // closed, so what was just approved can't be sent again while the list is read
    } catch (error) {
      setProblem(error instanceof Refused ? error.message : 'That didn’t work. Check the list and try again.');
      onResult(null);
    }
    setSending(false);
  }

  return (
    <section className={styles.batch} aria-labelledby="batch-title">
      <div className={styles.heading}>
        <h2 id="batch-title" ref={heading} tabIndex={-1} className={page.section}>
          Approve together
        </h2>
        {lines.length > 0 && <span className={styles.count}>{lines.length}</span>}
      </div>
      {result && <p role="status">{result}</p>}
      {problem && <p role="alert">{problem}</p>}
      {lines.length > 0 && (
        <p className={styles.gray}>
          Living-expense advances on the standard schedule that pass every check.
          {open && ' Open or remove any, then approve the rest.'}
        </p>
      )}
      {lines.length > 0 && !open && (
        <Button
          className={mergeClasses(button.pill, button.secondary, styles.review)}
          onClick={() => show(true)}
          aria-expanded={false}
        >
          Review {advances(lines.length)}
        </Button>
      )}
      {lines.length > 0 && open && (
        <>
          <ul className={styles.list}>
            {lines.map((line) =>
              removed.has(line.case_id) ? (
                <li key={line.case_id} className={mergeClasses(styles.item, styles.removed)}>
                  <span>{line.holder} is out of this batch.</span>
                  <Button
                    className={mergeClasses(button.pill, button.secondary)}
                    onClick={() => toggle(line.case_id, false)}
                    aria-label={`Add ${line.holder} back to the batch`}
                    autoFocus={toggled === line.case_id}
                  >
                    Add back
                  </Button>
                </li>
              ) : (
                <li key={line.case_id} className={styles.item}>
                  <div className={styles.top}>
                    <span className={styles.name}>{line.holder}</span>
                    {line.urgency && <UrgencyLabel urgency={line.urgency} />}
                    <span className={styles.amount}>{money(line.advance.amount)}</span>
                  </div>
                  <p className={styles.small}>
                    <span>{line.case_id}</span>
                    <span>{line.advance.source}</span>
                    {line.days_left !== null && <DaysLeft days={line.days_left} />}
                  </p>
                  <ul className={styles.checks} aria-label={`Checks for ${line.holder}`}>
                    {line.advance.checks.map((check) => (
                      <li key={check.title} className={styles.check} title={check.detail}>
                        <span className={styles.dot} aria-hidden="true" />
                        {check.title}
                        <span className={styles.hidden}>: passed</span>
                      </li>
                    ))}
                  </ul>
                  {/* An advance needs everything but the repair amount, so only that can leave the claim incomplete. */}
                  {line.evidence === 'Incomplete' && (
                    <p className={mergeClasses(styles.small, styles.check)}>
                      <span className={mergeClasses(styles.dot, styles.unsure)} aria-hidden="true" />
                      Evidence incomplete for the repair, which is reviewed separately.
                    </p>
                  )}
                  <p className={styles.small}>No fraud review is open.</p>
                  <div className={styles.actions}>
                    <a className={link.source} href={`#${line.case_id}`} aria-label={`Open ${line.holder}’s claim`}>
                      Open the claim →
                    </a>
                    <Button
                      className={mergeClasses(button.pill, button.secondary)}
                      onClick={() => toggle(line.case_id, true)}
                      aria-label={`Remove ${line.holder} from the batch`}
                      autoFocus={toggled === line.case_id}
                    >
                      Remove
                    </Button>
                  </div>
                </li>
              ),
            )}
          </ul>
          <div className={styles.decide}>
            <Button
              className={mergeClasses(button.pill, button.primary)}
              onClick={approve}
              disabledFocusable={sending || !kept.length}
            >
              {sending
                ? 'Approving…'
                : kept.length
                  ? `Approve ${advances(kept.length)}, ${money(total)}`
                  : 'Nothing to approve'}
            </Button>
            <Button className={mergeClasses(button.pill, button.secondary)} onClick={() => show(false)}>
              Close
            </Button>
          </div>
        </>
      )}
    </section>
  );
}
