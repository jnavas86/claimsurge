import { Button, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useEffect, useState } from 'react';
import { getClaims, getPolicies, type Claim, type Policy } from './api';
import { useButtonStyles } from './buttons';
import { capitalized, day, moment, money } from './format';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { color } from './theme';
import { TopBar } from './TopBar';

// The stand-in insurer system's own screen: a plain list of its records. New records show up without a reload.
const REFRESH_EVERY_MS = 5000;

const useStyles = makeStyles({
  // One column, narrow enough to read a row from its title to its status.
  column: { flex: '1 1 0', maxWidth: '880px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '56px' },
  section: { display: 'flex', flexDirection: 'column' },
  heading: { display: 'flex', flexDirection: 'column', gap: '10px', paddingBottom: '8px' },
  counted: { display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', paddingBottom: '8px' },
  subtitle: { fontSize: '20px', fontWeight: 500, letterSpacing: '-0.01em' },
  note: { fontSize: '13px', color: color.gray },
  empty: { color: color.gray },
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  // The design's row: a dot, a title and its status word, with the detail lines under them.
  row: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr) auto',
    columnGap: '16px',
    rowGap: '4px',
    alignItems: 'start',
    padding: '20px 0',
    borderBottom: `1px solid ${color.hairline}`,
  },
  dot: { width: '10px', height: '10px', marginTop: '7px', ...shorthands.borderRadius('999px') },
  title: { fontSize: '16px', fontWeight: 500 },
  details: { gridColumnStart: 2, gridColumnEnd: -1, display: 'flex', flexDirection: 'column', gap: '4px' },
  detail: { fontSize: '14px', color: color.gray },
  status: { fontSize: '13px', color: color.gray },
  block: { height: '64px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
  error: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '24px' },
});

/** The policies, and the claims kept up to date while the screen is open and visible. */
function useRecords() {
  const [records, setRecords] = useState<{ policies: Policy[]; claims: Claim[] }>();
  const [failed, setFailed] = useState(false);
  const [stale, setStale] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let stopped = false;
    let timer: number | undefined;
    let policies: Policy[] = [];

    async function refresh(first: boolean) {
      if (first || document.visibilityState === 'visible') {
        try {
          // Policies don't change, so they are read again only while there are none yet.
          if (!policies.length) policies = await getPolicies();
          const claims = await getClaims();
          if (stopped) return;
          setRecords({ policies, claims });
          setStale(false);
          first = false;
        } catch {
          if (stopped) return;
          if (first) return setFailed(true);
          setStale(true);
        }
      }
      timer = window.setTimeout(refresh, REFRESH_EVERY_MS, first);
    }

    setFailed(false);
    refresh(true);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [attempt]);

  return { records, failed, stale, retry: () => setAttempt((count) => count + 1) };
}

function Row({ dot, title, details, status }: { dot: string; title: string; details: string[]; status: string }) {
  const styles = useStyles();
  return (
    <li className={styles.row}>
      <span className={styles.dot} style={{ backgroundColor: dot }} aria-hidden="true" />
      <span className={styles.title}>{title}</span>
      <span className={styles.status}>{status}</span>
      <div className={styles.details}>
        {details.map((line, i) => (
          <span key={i} className={styles.detail}>
            {line}
          </span>
        ))}
      </div>
    </li>
  );
}

const PAYMENT: Record<string, string> = {
  advance: 'living-expense advance',
  repair: 'repair payment',
  limit: 'policy limit',
  coverage: 'coverage question',
};

/** One decision's lines: what was decided and by whom, then its reason and the documents behind it. */
function decisionLines(d: Claim['decisions'][number]) {
  const about = PAYMENT[d.kind] ? `, for the ${PAYMENT[d.kind]}` : '';
  const done = d.outcome === 'approved' ? `Approved ${money(d.amount)}` : capitalized(d.outcome);
  const changed = d.outcome === 'approved' && d.recommended_amount !== null && d.amount !== d.recommended_amount;
  return [
    `${done} by ${d.decided_by}, ${moment(d.decided_at)}${about}`,
    ...(changed ? [`Changed from the recommended ${money(d.recommended_amount!)}`] : []),
    ...(d.reason ? [`Reason: ${d.reason}`] : []),
    ...(d.documents.length ? [`Documents: ${d.documents.join('; ')}`] : []),
  ];
}

function ClaimRow({ claim, policy }: { claim: Claim; policy?: Policy }) {
  const decided = claim.decisions.at(-1);
  const paying = claim.payment_requests.length > 0;
  const status = paying ? 'Payment requested' : decided ? capitalized(decided.outcome) : 'Filed';
  const dot = paying || decided?.outcome === 'approved' ? color.green : decided?.outcome === 'denied' ? color.red : color.amber;
  return (
    <Row
      dot={dot}
      title={policy?.holder ?? claim.policy_id}
      status={status}
      details={[
        `${claim.claim_id} on policy ${claim.policy_id}, loss on ${day(claim.loss_date)}, filed ${moment(claim.filed_at)}`,
        ...(claim.description.startsWith('Simulated answer') ? ['Simulated answer, played by the demo control'] : []),
        ...claim.decisions.flatMap(decisionLines),
        ...claim.payment_requests.map((p) => `Payment of ${money(p.amount)} requested, ${moment(p.requested_at)}`),
      ]}
    />
  );
}

function PolicyRow({ policy }: { policy: Policy }) {
  return (
    <Row
      dot={policy.status === 'active' ? color.green : color.red}
      title={policy.holder}
      status={capitalized(policy.status)}
      details={[
        `${policy.policy_id}, ${policy.address}, ${policy.town}`,
        `Dwelling covered up to ${money(policy.coverage_a_dwelling)}`,
      ]}
    />
  );
}

export function ClaimsSystemScreen() {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const button = useButtonStyles();
  const { records, failed, stale, retry } = useRecords();

  useEffect(() => {
    document.title = 'Claims system · ClaimSurge demo';
  }, []);

  const holders = new Map(records?.policies.map((policy) => [policy.policy_id, policy]));

  return (
    <>
      <TopBar
        name="Claims system"
        note="Insurer stand-in · made-up data"
        mark={false}
        link={
          <a href="/" className={link.source}>
            ClaimSurge →
          </a>
        }
      />
      <main className={page.page} aria-busy={!records && !failed}>
        <div className={styles.column}>
          {failed ? (
            <div className={styles.error} role="alert">
              <p>The claims system couldn’t be reached.</p>
              <Button className={mergeClasses(button.pill, button.primary)} onClick={retry}>
                Try again
              </Button>
            </div>
          ) : !records ? (
            <Skeleton aria-label="Loading">
              {[1, 2, 3, 4].map((block) => (
                <SkeletonItem key={block} className={styles.block} />
              ))}
            </Skeleton>
          ) : (
            <>
              <section className={styles.section}>
                <div className={styles.heading}>
                  <h1 className={page.title}>Claims</h1>
                  <p className={styles.note}>
                    Claims, decisions and payment requests arrive here from ClaimSurge. Nobody types them in.
                  </p>
                  {stale && (
                    <p className={styles.note} role="status">
                      Not updating right now. Trying again.
                    </p>
                  )}
                </div>
                {records.claims.length ? (
                  <ul className={styles.list}>
                    {records.claims.map((claim) => (
                      <ClaimRow key={claim.claim_id} claim={claim} policy={holders.get(claim.policy_id)} />
                    ))}
                  </ul>
                ) : (
                  <p className={styles.empty}>Claims will appear here once a policyholder confirms one.</p>
                )}
              </section>
              <section className={styles.section}>
                <div className={styles.counted}>
                  <h2 className={styles.subtitle}>Policies</h2>
                  <span className={styles.note}>{records.policies.length}</span>
                </div>
                {records.policies.length ? (
                  <ul className={styles.list}>
                    {records.policies.map((policy) => (
                      <PolicyRow key={policy.policy_id} policy={policy} />
                    ))}
                  </ul>
                ) : (
                  <p className={styles.empty}>Policies will appear here once Reset demo in ClaimSurge loads them.</p>
                )}
              </section>
            </>
          )}
        </div>
      </main>
    </>
  );
}
