import { Button, Field, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem, Textarea } from '@fluentui/react-components';
import { useState, type FormEvent } from 'react';
import { addReviewNote, closeReview, getReviews, Refused, type Review, type ReviewClaim } from './api';
import { useButtonStyles } from './buttons';
import { day, floridaDay, moment, money } from './format';
import { ReviewMark } from './labels';
import { LoadFailure } from './LoadFailure';
import { usePageStyles } from './pageStyles';
import { color, PHONE } from './theme';
import { useLoad } from './useLoad';

const useStyles = makeStyles({
  screen: { maxWidth: '1280px', marginLeft: 'auto', marginRight: 'auto', padding: '48px var(--page-side, 48px) 72px', [PHONE]: { paddingLeft: '24px', paddingRight: '24px' } },
  lead: { color: color.gray, marginTop: '10px', maxWidth: '72ch' },
  review: { display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start', gap: '64px', marginTop: '32px' },
  main: { display: 'flex', flexDirection: 'column', gap: '56px' },
  side: { gap: '56px' },
  // The design's panel, once: the finding.
  panel: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-start',
    gap: '16px',
    padding: '32px',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('20px'),
    [PHONE]: { padding: '24px' },
  },
  title: { fontSize: '22px', fontWeight: 500, letterSpacing: '-0.01em', lineHeight: '1.25', textWrap: 'balance' },
  small: { fontSize: '13px', color: color.gray },
  gray: { color: color.gray },
  section: { display: 'flex', flexDirection: 'column', gap: '12px' },
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  row: { display: 'flex', flexDirection: 'column', gap: '6px', padding: '20px 0', borderBottom: `1px solid ${color.hairline}` },
  top: { display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', justifyContent: 'space-between', columnGap: '16px' },
  name: { fontSize: '16px', fontWeight: 500 },
  // The roof, in gray, and where the estimate's charge falls, as an ink line that sits in the same place on every row.
  bar: { position: 'relative', height: '8px', marginTop: '4px', marginBottom: '4px', backgroundColor: color.hairline, ...shorthands.borderRadius('999px') },
  roof: { position: 'absolute', top: 0, bottom: 0, left: 0, backgroundColor: color.outline, ...shorthands.borderRadius('999px') },
  charged: { position: 'absolute', top: '-4px', bottom: '-4px', width: '2px', marginLeft: '-1px', backgroundColor: color.ink },
  line: { display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', columnGap: '16px', padding: '12px 0', borderBottom: `1px solid ${color.hairline}`, fontSize: '14px' },
  amounts: { color: color.gray, fontVariantNumeric: 'tabular-nums' },
  grid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
    gap: '16px',
    [PHONE]: { gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' },
  },
  figure: { margin: 0, display: 'flex', flexDirection: 'column', gap: '10px' },
  picture: { display: 'block', width: '100%', height: 'auto', aspectRatio: '1', backgroundColor: color.soft, ...shorthands.borderRadius('16px') },
  caption: { fontSize: '13px', color: color.gray },
  madeUp: { fontSize: '12px', color: color.gray },
  quote: { margin: 0, paddingLeft: '16px', borderLeft: `2px solid ${color.outline}`, overflowWrap: 'anywhere' },
  form: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '16px' },
  field: {
    alignSelf: 'stretch',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('16px'),
    '::after': { display: 'none' },
    ':focus-within': { outlineStyle: 'solid', outlineWidth: '2px', outlineColor: color.ink, outlineOffset: '2px' },
  },
  fieldWrap: { alignSelf: 'stretch' },
  buttons: { display: 'flex', flexWrap: 'wrap', gap: '10px' },
  block: { height: '220px', marginTop: '32px', ...shorthands.borderRadius('20px') },
});

/** The SIU investigator's screen (capability 8): each flag with its linked claims and their evidence, the investigator's
 * notes, and two outcomes, clear or confirm. Neither approves or pays anything. */
export function SiuScreen() {
  const styles = useStyles();
  const page = usePageStyles();
  const [changes, setChanges] = useState(0);
  const { data: reviews, failed, error, retry } = useLoad(getReviews, '', changes);
  const changed = () => setChanges((count) => count + 1);

  return (
    <main className={styles.screen} aria-busy={!reviews && !failed}>
      <h1 className={page.title}>Claims held for review</h1>
      {failed ? (
        <LoadFailure error={error} message="The reviews couldn’t be read." onRetry={retry} />
      ) : !reviews ? (
        <Skeleton aria-label="Loading">
          <SkeletonItem className={styles.block} />
        </Skeleton>
      ) : !reviews.length ? (
        <p className={styles.lead}>A claim will appear here when the agents find a pattern across claims that needs your review.</p>
      ) : (
        <>
          <p className={styles.lead}>Made-up claims. A review holds only the evidence in question. An adjuster still decides every claim.</p>
          {reviews.map((review) => (
            <ReviewBlock key={review.id} review={review} onChange={changed} />
          ))}
        </>
      )}
    </main>
  );
}

function ReviewBlock({ review, onChange }: { review: Review; onChange: () => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  return (
    <div className={styles.review}>
      <div className={mergeClasses(page.main, styles.main)}>
        <Finding review={review} />
        <Claims review={review} />
        <Lines claims={review.claims} />
        <Sent claims={review.claims} />
      </div>
      <aside className={mergeClasses(page.side, styles.side)}>
        <Outcome review={review} onChange={onChange} />
        <Notes review={review} onChange={onChange} />
      </aside>
    </div>
  );
}

function Finding({ review }: { review: Review }) {
  const styles = useStyles();
  return (
    <section className={styles.panel} aria-labelledby={`finding-${review.id}`}>
      <p className={styles.small}>
        {review.contractor}, {review.claims.length} claims, opened {floridaDay(review.opened_at)}
      </p>
      <h2 id={`finding-${review.id}`} className={styles.title}>
        {review.evidence}
      </h2>
      <ReviewMark review={review} />
      <p className={styles.gray}>
        {review.reason
          ? `The comparison agent asked for this review: ${review.reason}`
          : review.judged
            ? 'The comparison agent asked for this review.'
            : 'There’s no judgment from the comparison agent, so a person looks.'}
      </p>
    </section>
  );
}

const number = (value: number) => value.toLocaleString('en-US');

/** Each linked claim: its roof beside what its estimate charges, and where its repair stands. */
function Claims({ review }: { review: Review }) {
  const styles = useStyles();
  const page = usePageStyles();
  const widest = Math.max(...review.claims.flatMap((claim) => [claim.roof_sqft, claim.charged_sqft ?? 0]));
  const share = (sqft: number) => `${(sqft / widest) * 100}%`;
  return (
    <section className={styles.section} aria-labelledby={`claims-${review.id}`}>
      <h2 id={`claims-${review.id}`} className={page.section}>
        Linked claims
      </h2>
      <p className={styles.small}>Gray is each home’s roof. The black line is the roof area its estimate charges for.</p>
      <ul className={styles.list}>
        {review.claims.map((claim) => (
          <li key={claim.case_id} className={styles.row}>
            <div className={styles.top}>
              <span className={styles.name}>{claim.holder}</span>
              <span className={styles.small}>{standing(review, claim)}</span>
            </div>
            <p className={styles.small}>
              {claim.case_id}, {claim.address}, {claim.town}
            </p>
            <div className={styles.bar} aria-hidden="true">
              <span className={styles.roof} style={{ width: share(claim.roof_sqft) }} />
              {claim.charged_sqft && <span className={styles.charged} style={{ left: share(claim.charged_sqft) }} />}
            </div>
            <p>
              {claim.charged_sqft ? `${number(claim.charged_sqft)} sq ft of shingles charged` : 'No shingles charged'} on a{' '}
              {number(claim.roof_sqft)} sq ft roof
            </p>
            <p className={styles.small}>
              Estimate {money(claim.total)}, signed {day(claim.signed_date)}.{' '}
              {claim.held &&
                (claim.second_estimate
                  ? `A second estimate was asked for${claim.second_estimate.sent ? '' : ', in a message not really sent'}.`
                  : 'No second estimate asked for yet.')}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function standing(review: Review, claim: ReviewClaim) {
  if (claim.approved) return `Repair approved ${floridaDay(claim.approved.at)}, ${money(claim.approved.amount)}`;
  if (!claim.held) return 'Covered by an earlier review';
  if (review.status === 'open') return 'Repair on hold';
  return review.status === 'confirmed' ? 'Repair to be decided from other evidence' : 'Hold lifted';
}

const UNITS: Record<string, string> = { square: 'squares', sheet: 'sheets', load: 'loads', each: '', 'linear ft': 'linear ft' };
const COUNTS = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
const count = (value: number) => COUNTS[value] ?? String(value);

/** The estimates line by line: what's the same on every claim, and where one differs. */
function Lines({ claims }: { claims: ReviewClaim[] }) {
  const styles = useStyles();
  const page = usePageStyles();
  const codes = [...new Set(claims.flatMap((claim) => claim.lines.map((line) => line.code)))];
  return (
    <section className={styles.section} aria-labelledby="lines-title">
      <h2 id="lines-title" className={page.section}>
        The estimates, line by line
      </h2>
      <ul className={styles.list}>
        {codes.map((code) => {
          const found = claims.map((claim) => ({ claim, line: claim.lines.find((line) => line.code === code) }));
          const groups = new Map<string, string[]>();
          for (const { claim, line } of found) {
            const unit = line ? (UNITS[line.unit] ?? line.unit) : '';
            const value = line ? `${number(line.quantity)}${unit && ` ${unit}`} × ${money(line.unit_price)}` : 'Not charged';
            groups.set(value, [...(groups.get(value) ?? []), claim.holder]);
          }
          const several = [...groups].sort((a, b) => b[1].length - a[1].length);
          return (
            <li key={code} className={styles.line}>
              <span>{found.find((each) => each.line)!.line!.description}</span>
              <span className={styles.amounts}>
                {several.length === 1
                  ? `${several[0][0]} on all ${count(claims.length)}`
                  : several
                      .map(([value, holders]) =>
                        holders.length === 1 ? `${value} for ${holders[0]}` : `${value} on ${count(holders.length)}`,
                      )
                      .join(', ')}
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

const TITLES = { aerial_before: 'Aerial, before', aerial_after: 'Aerial, after' };

/** What was sent on each claim: the pictures, what the evidence agent saw in them, and the policyholder's words. */
function Sent({ claims }: { claims: ReviewClaim[] }) {
  const styles = useStyles();
  const page = usePageStyles();
  return (
    <section className={styles.section} aria-labelledby="sent-title">
      <h2 id="sent-title" className={page.section}>
        What was sent
      </h2>
      <ul className={styles.list}>
        {claims.map((claim) => (
          <li key={claim.case_id} className={styles.row}>
            <h3 className={styles.name}>{claim.holder}</h3>
            <div className={styles.grid}>
              {[
                ...claim.pictures.map((picture) => ({ url: picture.url, title: TITLES[picture.name] })),
                ...claim.photos.map((photo) => ({ url: photo.url, title: photo.label })),
              ].map(({ url, title }) => (
                <figure key={url} className={styles.figure}>
                  <img
                    className={styles.picture}
                    src={`${url}&width=344`}
                    width={344}
                    height={344}
                    loading="lazy"
                    alt={`${title}: ${claim.address}. AI-generated.`}
                  />
                  <figcaption className={styles.caption}>{title}</figcaption>
                </figure>
              ))}
            </div>
            {claim.house && <p>The pictures show: {claim.house.seen}</p>}
            {claim.statement && <blockquote className={styles.quote}>“{claim.statement}”</blockquote>}
          </li>
        ))}
      </ul>
      <p className={styles.madeUp}>All images in this demo are AI-generated.</p>
    </section>
  );
}

/** The two outcomes. Once one is saved, it's shown instead. */
function Outcome({ review, onChange }: { review: Review; onChange: () => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const button = useButtonStyles();
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');

  async function save(outcome: 'cleared' | 'confirmed') {
    if (busy) return;
    setBusy(true);
    setProblem('');
    try {
      await closeReview(review.id, outcome, reason);
      onChange();
    } catch (error) {
      setProblem(error instanceof Refused ? error.message : 'That couldn’t be saved. Try again.');
    }
    setBusy(false);
  }

  return (
    <section className={styles.section} aria-labelledby={`outcome-${review.id}`}>
      <h2 id={`outcome-${review.id}`} className={page.section}>
        Your outcome
      </h2>
      {review.outcome ? (
        <>
          <p>
            {review.status === 'confirmed' ? 'Finding confirmed' : 'Cleared'} by {review.outcome.by} on{' '}
            {moment(review.outcome.at)}.
          </p>
          <blockquote className={styles.quote}>“{review.outcome.reason}”</blockquote>
          <p className={styles.small}>
            {review.status === 'confirmed'
              ? 'Sent to the adjuster and the supervisor. The adjuster decides each claim from other evidence.'
              : 'The hold is lifted, and the claims are back in the adjuster’s queue.'}
          </p>
        </>
      ) : (
        <form className={styles.form} onSubmit={(event) => { event.preventDefault(); save('confirmed'); }}>
          <p className={styles.gray}>
            Clearing lifts the hold. Confirming sends your finding to the adjuster and the supervisor. The adjuster still
            decides.
          </p>
          <Field label="Your finding, or why you’re clearing it" className={styles.fieldWrap}>
            <Textarea
              required
              maxLength={1000}
              rows={4}
              resize="vertical"
              appearance="filled-darker"
              className={styles.field}
              value={reason}
              onChange={(_, data) => setReason(data.value)}
            />
          </Field>
          <div className={styles.buttons}>
            <Button type="submit" className={mergeClasses(button.pill, button.primary)} disabledFocusable={busy}>
              Confirm the finding
            </Button>
            <Button className={mergeClasses(button.pill, button.secondary)} onClick={() => save('cleared')} disabledFocusable={busy}>
              Clear the review
            </Button>
          </div>
          {problem && <p role="alert">{problem}</p>}
        </form>
      )}
    </section>
  );
}

function Notes({ review, onChange }: { review: Review; onChange: () => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const button = useButtonStyles();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');

  async function save(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setProblem('');
    try {
      await addReviewNote(review.id, text);
      setText('');
      onChange();
    } catch (error) {
      setProblem(error instanceof Refused ? error.message : 'That couldn’t be saved. Try again.');
    }
    setBusy(false);
  }

  return (
    <section className={styles.section} aria-labelledby={`notes-${review.id}`}>
      <h2 id={`notes-${review.id}`} className={page.section}>
        Your notes
      </h2>
      <p className={styles.small}>Only the SIU sees these. The adjuster and the supervisor don’t.</p>
      {review.notes.length > 0 && (
        <ol className={styles.list}>
          {review.notes.map((note, index) => (
            <li key={index} className={styles.row}>
              <p>{note.text}</p>
              <p className={styles.small}>
                {note.by}, {moment(note.at)}
              </p>
            </li>
          ))}
        </ol>
      )}
      <form className={styles.form} onSubmit={save}>
        <Field label="Add a note" className={styles.fieldWrap}>
          <Textarea
            required
            maxLength={1000}
            rows={3}
            resize="vertical"
            appearance="filled-darker"
            className={styles.field}
            value={text}
            onChange={(_, data) => setText(data.value)}
          />
        </Field>
        <Button type="submit" className={mergeClasses(button.pill, button.secondary)} disabledFocusable={busy}>
          Save note
        </Button>
        {problem && <p role="alert">{problem}</p>}
      </form>
    </section>
  );
}
