import { makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { getCase, type Case, type Picture } from './api';
import { capitalized, day, money } from './format';
import { EvidenceStatus, UrgencyLabel } from './labels';
import { useLinkStyles } from './links';
import { LoadFailure } from './LoadFailure';
import { usePageStyles } from './pageStyles';
import { color, PHONE } from './theme';
import { useLoad } from './useLoad';

const TITLES: Record<Picture['name'], string> = { aerial_before: 'Aerial, before', aerial_after: 'Aerial, after' };

const useStyles = makeStyles({
  column: { gap: '56px' },
  back: { alignSelf: 'flex-start' },
  heading: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px' },
  numbers: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '10px', fontSize: '13px', color: color.gray },
  gray: { color: color.gray },
  section: { display: 'flex', flexDirection: 'column', gap: '20px' },
  // Before and after side by side, each shown at most 344 wide, and one above the other on a phone.
  pictures: {
    display: 'grid',
    gridTemplateColumns: 'repeat(2, minmax(0, 344px))',
    gap: '16px',
    [PHONE]: { gridTemplateColumns: 'minmax(0, 1fr)' },
  },
  figure: { margin: 0, display: 'flex', flexDirection: 'column', gap: '10px' },
  picture: {
    display: 'block',
    width: '100%',
    height: 'auto',
    aspectRatio: '1',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('16px'),
  },
  caption: { fontSize: '13px', lineHeight: '1.45', color: color.gray },
  captionTitle: { display: 'block', fontWeight: 500, color: color.ink },
  madeUp: { fontSize: '12px', color: color.gray },
  facts: { margin: 0, maxWidth: '704px' },
  fact: {
    display: 'flex',
    justifyContent: 'space-between',
    gap: '16px',
    padding: '14px 0',
    borderBottom: `1px solid ${color.hairline}`,
  },
  term: { color: color.gray },
  value: { margin: 0, textAlign: 'right' },
  title: { width: 'min(260px, 100%)', height: '44px', marginBottom: '24px', ...shorthands.borderRadius('16px') },
  square: { width: 'min(344px, 100%)', height: '344px', ...shorthands.borderRadius('16px') },
});

/** What the policyholder said, in one sentence, and whether the demo control played it. */
function answered({ damaged, livable, simulated }: NonNullable<Case['answer']>) {
  if (!damaged) return 'Closed: the policyholder reported no damage. No claim was filed.';
  const said = `Claim filed: the policyholder confirmed damage${livable ? '' : ' and can’t live there'}.`;
  return simulated ? `${said} Simulated answer, played by the demo control.` : said;
}

export function CaseView({ caseId }: { caseId: string }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const { data: found, failed, error, retry } = useLoad(() => getCase(caseId), caseId);

  return (
    <div className={mergeClasses(page.main, styles.column)} aria-busy={!found && !failed}>
      <div className={styles.heading}>
        <a href="#" className={mergeClasses(link.source, styles.back)}>
          ← Your claims
        </a>
        {found && (
          <>
            <span className={styles.numbers}>
              {found.urgency && <UrgencyLabel urgency={found.urgency} />}
              Case {found.case_id} · Policy {found.policy_id}
            </span>
            <h1 className={page.title}>{found.policy.holder}</h1>
            <p className={styles.gray}>
              {found.policy.address}, {found.policy.town}, Florida
            </p>
            {found.answer && <p>{answered(found.answer)}</p>}
            {found.evidence && <EvidenceStatus evidence={found.evidence} />}
          </>
        )}
      </div>
      {failed ? (
        <LoadFailure error={error} message={`Case ${caseId} couldn’t be read.`} onRetry={retry} />
      ) : !found ? (
        <Skeleton aria-label="Loading">
          <SkeletonItem className={styles.title} />
          <SkeletonItem className={styles.square} />
        </Skeleton>
      ) : (
        <>
          <Imagery found={found} />
          <PolicyFacts found={found} />
        </>
      )}
    </div>
  );
}

function Imagery({ found }: { found: Case }) {
  const styles = useStyles();
  const page = usePageStyles();
  return (
    <section className={styles.section}>
      <h2 className={page.section}>Aerial imagery</h2>
      {found.pictures.length ? (
        <>
          <div className={styles.pictures}>
            {found.pictures.map((picture) => (
              <figure key={picture.name} className={styles.figure}>
                {/* Each screen asks for the width it shows: 344, or 688 on a sharp screen. */}
                <img
                  className={styles.picture}
                  src={`${picture.url}&width=344`}
                  srcSet={`${picture.url}&width=344 344w, ${picture.url}&width=688 688w`}
                  sizes="(max-width: 600px) calc(100vw - 48px), 344px"
                  width={344}
                  height={344}
                  alt={`${TITLES[picture.name]}: ${found.policy.address}. AI-generated.`}
                />
                <figcaption className={styles.caption}>
                  <span className={styles.captionTitle}>{TITLES[picture.name]}</span>
                  Imagery source, {day(picture.taken)}
                </figcaption>
              </figure>
            ))}
          </div>
          <p className={styles.madeUp}>All images in this demo are AI-generated.</p>
        </>
      ) : (
        <p className={page.empty}>Aerial imagery not received yet.</p>
      )}
    </section>
  );
}

function PolicyFacts({ found }: { found: Case }) {
  const styles = useStyles();
  const page = usePageStyles();
  const policy = found.policy;
  const facts = [
    ['Status', capitalized(policy.status)],
    ['Policy form', policy.form],
    ['Dwelling covered up to', money(policy.coverage_a_dwelling)],
    ['Living expenses covered up to', money(policy.coverage_d_living_expense)],
    ['Hurricane deductible', `${money(policy.hurricane_deductible)} (${policy.hurricane_deductible_pct}%)`],
    ['Wind', policy.covers_wind ? 'Covered' : 'Not covered'],
    ['Flood', policy.covers_flood ? 'Covered' : 'Not covered'],
    ['Household', `${policy.household_size} ${policy.household_size === 1 ? 'person' : 'people'}`],
    ['Home', `Built ${policy.year_built}, roof ${policy.roof_age_years} years old${policy.waterfront ? ', on the water' : ''}`],
    ['Phone', policy.phone],
    ['Distance from the storm’s center', `${found.km_from_storm_center.toFixed(1)} km`],
  ];

  return (
    <section className={styles.section}>
      <h2 className={page.section}>Policy</h2>
      <dl className={styles.facts}>
        {facts.map(([term, value]) => (
          <div key={term} className={styles.fact}>
            <dt className={styles.term}>{term}</dt>
            <dd className={styles.value}>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
