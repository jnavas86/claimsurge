import { Button, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useState } from 'react';
import { getReviewNotices, getStorm, loadStorm } from './api';
import { useButtonStyles } from './buttons';
import { DemoControl } from './DemoControl';
import { day, floridaDay } from './format';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { ScreenError } from './states';
import { color, PHONE } from './theme';
import { useLoad } from './useLoad';

const useStyles = makeStyles({
  column: { gap: '56px' },
  heading: { display: 'flex', flexDirection: 'column', gap: '10px' },
  gray: { color: color.gray },
  // The design's panel, used once, for what matters most.
  panel: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-start',
    gap: '24px',
    padding: '32px',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('20px'),
  },
  counted: { display: 'flex', flexDirection: 'column', gap: '6px' },
  amount: { fontSize: '56px', fontWeight: 300, letterSpacing: '-0.04em', lineHeight: '1' },
  section: { display: 'flex', flexDirection: 'column', gap: '10px' },
  block: { height: '160px', ...shorthands.borderRadius('20px') },
  // design.md's row: a dot, a title, its detail and the status at the right.
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  notice: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr) auto',
    columnGap: '16px',
    padding: '20px 0',
    borderBottom: `1px solid ${color.hairline}`,
    [PHONE]: { gridTemplateColumns: '10px minmax(0, 1fr)' },
  },
  dot: { width: '10px', height: '10px', marginTop: '7px', ...shorthands.borderRadius('999px') },
  words: { display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '14px', overflowWrap: 'anywhere' },
  name: { fontSize: '16px', fontWeight: 500 },
  status: { fontSize: '13px', color: color.gray, [PHONE]: { gridColumnStart: '2' } },
  row: { height: '72px', ...shorthands.borderRadius('16px') },
});

/** What the supervisor is told of SIU reviews: one still open at its due date, and confirmed findings. */
function SiuReviews() {
  const styles = useStyles();
  const page = usePageStyles();
  const { data: reviews, failed, retry } = useLoad(getReviewNotices);
  return (
    <section className={styles.section} aria-labelledby="siu-title">
      <h2 id="siu-title" className={page.section}>
        SIU reviews
      </h2>
      {failed ? (
        <ScreenError message="The reviews couldn’t be read." onRetry={retry} />
      ) : !reviews ? (
        <Skeleton aria-label="Loading">
          <SkeletonItem className={styles.row} />
        </Skeleton>
      ) : !reviews.length ? (
        <p className={page.empty}>A review still open at its due date, and a confirmed finding, will appear here.</p>
      ) : (
        <ul className={styles.list}>
          {reviews.map((review) => {
            const late = review.status === 'open';
            return (
              <li key={review.id} className={styles.notice}>
                <span className={styles.dot} style={{ backgroundColor: late ? color.red : color.amber }} aria-hidden="true" />
                <span className={styles.words}>
                  <span className={styles.name}>
                    {review.contractor}, {review.claims.length} claims
                  </span>
                  <span>
                    {late
                      ? `Escalated to you: the review was due ${floridaDay(review.due_at)} and is still open.`
                      : `${review.decided_by} confirmed: “${review.finding}”`}
                  </span>
                  <span className={styles.gray}>{review.evidence}</span>
                  <span className={styles.gray}>{review.claims.join(', ')}</span>
                </span>
                <span className={styles.status}>{late ? 'Overdue' : 'Confirmed'}</span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

export function SupervisorScreen({ onSwitch }: { onSwitch: (roleId: string) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const button = useButtonStyles();
  const { data: storm, failed, setData, retry } = useLoad(getStorm);
  const [loading, setLoading] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);

  async function load() {
    if (loading) return;
    setLoading(true);
    setLoadFailed(false);
    try {
      setData(await loadStorm());
    } catch {
      setLoadFailed(true);
    }
    setLoading(false);
  }

  const loaded = storm && storm.cases >= storm.homes_in_path;

  return (
    <main className={page.page} aria-busy={!storm && !failed}>
      <div className={mergeClasses(page.main, styles.column)}>
        <div className={styles.heading}>
          <h1 className={page.title}>{storm?.name ?? 'The storm'}</h1>
          {storm && (
            <p className={styles.gray}>
              Made landfall on {day(storm.landfall.slice(0, 10))} as a Category {storm.category}.
            </p>
          )}
        </div>
        {failed ? (
          <ScreenError message="The storm couldn’t be read." onRetry={retry} />
        ) : !storm ? (
          <Skeleton aria-label="Loading">
            <SkeletonItem className={styles.block} />
          </Skeleton>
        ) : loaded ? (
          <section className={styles.panel} aria-label="Cases opened">
            <p className={styles.counted}>
              <span className={styles.amount}>{storm.cases}</span>
              <span>cases opened, one for every home in the storm’s path.</span>
            </p>
            <button type="button" className={mergeClasses(link.source, link.button)} onClick={() => onSwitch('adjuster')}>
              Back to the adjuster’s queue →
            </button>
          </section>
        ) : (
          <section className={styles.panel} aria-label="Load the storm">
            <p>
              {storm.cases
                ? `${storm.cases} of ${storm.homes_in_path} cases are open. Load the storm again to open the rest.`
                : `Loading the storm opens a case for each of the ${storm.homes_in_path} homes in its path.`}
            </p>
            <Button className={mergeClasses(button.pill, button.primary)} onClick={load} disabledFocusable={loading}>
              {loading ? 'Opening cases…' : 'Load the storm'}
            </Button>
            {loadFailed && <p role="alert">The storm didn’t load. Try again.</p>}
          </section>
        )}
        {storm && <DemoControl cases={storm.cases} />}
        <SiuReviews />
        <section className={styles.section}>
          <h2 className={page.section}>Requests to decide</h2>
          <p className={page.empty}>
            Drone flights and site visits above the spending limit will appear here when an agent asks for one.
          </p>
        </section>
      </div>
    </main>
  );
}
