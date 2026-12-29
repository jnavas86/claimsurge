import {
  Accordion,
  AccordionHeader,
  AccordionItem,
  AccordionPanel,
  makeStyles,
  shorthands,
} from '@fluentui/react-components';
import type { ReactNode } from 'react';
import type { Case, Estimate, Picture } from './api';
import { Bubble } from './Bubble';
import { capitalized, day, money } from './format';
import { usePageStyles } from './pageStyles';
import type { Target } from './sources';
import { color, PHONE } from './theme';

const TITLES: Record<Picture['name'], string> = { aerial_before: 'Aerial, before', aerial_after: 'Aerial, after' };

const useStyles = makeStyles({
  section: { display: 'flex', flexDirection: 'column', gap: '20px' },
  pictureBlock: { display: 'flex', flexDirection: 'column', gap: '20px', scrollMarginTop: '24px' },
  grid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
    gap: '16px',
    [PHONE]: { gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' },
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
  // The records as design.md's rows: a title, one line about it, and a hairline below. Each opens.
  record: { borderBottom: `1px solid ${color.hairline}`, scrollMarginTop: '24px' },
  header: { fontFamily: 'inherit' },
  button: { minHeight: '44px', padding: '16px 0', textAlign: 'left', lineHeight: '1.55' },
  // Fluent turns the chevron with a transition written on the element, so only !important can stop it for
  // people who asked for less motion.
  chevron: { '& svg': { '@media (prefers-reduced-motion: reduce)': { transition: 'none !important' } } },
  headerText: { display: 'flex', flexDirection: 'column', gap: '2px', flexGrow: 1, minWidth: 0, paddingRight: '16px' },
  recordTitle: { fontSize: '16px', fontWeight: 500 },
  summary: { fontSize: '13px', color: color.gray, overflowWrap: 'anywhere' },
  body: { margin: 0, padding: '0 0 20px', display: 'flex', flexDirection: 'column', gap: '16px', fontSize: '14px' },
  facts: { margin: 0 },
  fact: {
    display: 'flex',
    justifyContent: 'space-between',
    gap: '16px',
    padding: '8px 0',
    borderTop: `1px solid ${color.hairline}`,
    ':first-child': { borderTopStyle: 'none' },
  },
  term: { color: color.gray },
  value: { margin: 0, textAlign: 'right' },
  lines: { listStyleType: 'none', margin: 0, padding: 0 },
  line: {
    display: 'flex',
    justifyContent: 'space-between',
    gap: '16px',
    padding: '10px 0',
    borderBottom: `1px solid ${color.hairline}`,
  },
  small: { fontSize: '13px', color: color.gray },
  flag: { display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', color: color.gray },
  dot: { flexShrink: 0, width: '10px', height: '10px', backgroundColor: color.amber, ...shorthands.borderRadius('999px') },
  thread: { listStyleType: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: '24px' },
  file: { display: 'flex', flexDirection: 'column', gap: '4px' },
  fileName: { fontWeight: 500 },
  text: { color: color.gray, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' },
});

/** The pictures, then the records the checklist's sources point to, each one closed until you open it. */
export function EvidenceRecords({
  found,
  open,
  onToggle,
}: {
  found: Case;
  open: Target[];
  onToggle: (open: Target[]) => void;
}) {
  const styles = useStyles();
  const page = usePageStyles();
  const { policy, storm_record: storm } = found;
  return (
    <section className={styles.section} aria-labelledby="evidence-title">
      <h2 id="evidence-title" className={page.section}>
        Evidence
      </h2>
      <Pictures found={found} />
      <Accordion multiple collapsible openItems={open} onToggle={(_, data) => onToggle(data.openItems as Target[])}>
        <RecordRow
          target="policy"
          title="Policy record"
          summary={`${policy.policy_id}, ${policy.status}. Wind ${covered(policy.covers_wind)}, flood ${covered(policy.covers_flood)}.`}
        >
          <Facts
            facts={[
              ['Status', capitalized(policy.status)],
              ['Policy form', policy.form],
              ['Dwelling covered up to', money(policy.coverage_a_dwelling)],
              ['Living expenses covered up to', money(policy.coverage_d_living_expense)],
              ['Hurricane deductible', `${money(policy.hurricane_deductible)} (${policy.hurricane_deductible_pct}%)`],
              ['Wind', policy.covers_wind ? 'Covered' : 'Not covered'],
              ['Flood', policy.covers_flood ? 'Covered' : 'Not covered'],
              ['Household', `${policy.household_size} ${policy.household_size === 1 ? 'person' : 'people'}`],
              ['Home', `Built ${policy.year_built}, roof ${policy.roof_sqft.toLocaleString('en-US')} sq ft, ${policy.roof_age_years} years old${policy.waterfront ? ', on the water' : ''}`],
              ['Phone', policy.phone],
            ]}
          />
        </RecordRow>
        <RecordRow
          target="storm"
          title="Storm data"
          summary={`${storm.name}, category ${storm.category}. The home is ${found.km_from_storm_center} km from its center line.`}
        >
          <Facts
            facts={[
              ['Storm', `${storm.name}, category ${storm.category}`],
              ['Landfall', day(storm.landfall.slice(0, 10))],
              ['Home to the storm’s center line', `${found.km_from_storm_center} km`],
              ['The path reaches', `${storm.reach_km} km each side`],
            ]}
          />
        </RecordRow>
        {found.estimate && <EstimateRecord found={found} estimate={found.estimate} />}
        {found.messages.length > 0 && (
          <RecordRow
            target="messages"
            title="Messages"
            summary={`${found.messages.length} ${found.messages.length === 1 ? 'message' : 'messages'} with the AI assistant. Nothing is really sent.`}
          >
            <ol className={styles.thread} aria-label="Messages">
              {found.messages.map((message, index) => (
                <Bubble
                  key={index}
                  message={message}
                  from={
                    message.from === 'assistant'
                      ? 'AI assistant'
                      : `${policy.holder}${found.answer?.simulated ? ' (simulated)' : ''}`
                  }
                  footer={message.reach && <p>{message.reach}</p>}
                />
              ))}
            </ol>
          </RecordRow>
        )}
        {found.statement && (
          <RecordRow
            target="statement"
            title="Policyholder’s statement"
            summary={`What ${policy.holder.split(' ')[0]} said about the damage`}
          >
            <p>“{found.statement}”</p>
          </RecordRow>
        )}
        {found.uploads.length > 0 && (
          <RecordRow target="files" title="Uploaded files" summary={found.uploads.map((file) => file.name).join(', ')}>
            {found.uploads.map((file) => (
              <div key={file.name} className={styles.file}>
                <p className={styles.fileName}>{file.name}</p>
                <p className={styles.text}>{file.text}</p>
              </div>
            ))}
          </RecordRow>
        )}
      </Accordion>
    </section>
  );
}

const covered = (is: boolean) => (is ? 'covered' : 'not covered');

function Pictures({ found }: { found: Case }) {
  const styles = useStyles();
  const page = usePageStyles();
  const address = found.policy.address;
  const shown = [
    ...found.pictures.map((picture) => ({
      url: picture.url,
      title: TITLES[picture.name],
      from: `Imagery source, ${day(picture.taken)}`,
    })),
    ...found.photos.map((photo) => ({ url: photo.url, title: photo.label, from: 'Policyholder photo' })),
  ];
  return (
    <div id="record-pictures" tabIndex={-1} className={styles.pictureBlock}>
      {!found.pictures.length && <p className={page.empty}>Aerial imagery not received yet.</p>}
      {shown.length > 0 && (
        <>
          <div className={styles.grid}>
            {shown.map(({ url, title, from }) => (
              <figure key={url} className={styles.figure}>
                {/* 344 wide is twice what this screen shows, so it's sharp on sharp screens too. */}
                <img
                  className={styles.picture}
                  src={`${url}&width=344`}
                  width={344}
                  height={344}
                  alt={`${title}: ${address}. AI-generated.`}
                />
                <figcaption className={styles.caption}>
                  <span className={styles.captionTitle}>{title}</span>
                  {from}
                </figcaption>
              </figure>
            ))}
          </div>
          <p className={styles.madeUp}>All images in this demo are AI-generated.</p>
        </>
      )}
    </div>
  );
}

function RecordRow({
  target,
  title,
  summary,
  children,
}: {
  target: Target;
  title: string;
  summary: string;
  children: ReactNode;
}) {
  const styles = useStyles();
  return (
    <AccordionItem value={target} id={`record-${target}`} className={styles.record}>
      <AccordionHeader
        expandIconPosition="end"
        className={styles.header}
        button={{ className: styles.button }}
        expandIcon={{ className: styles.chevron }}
      >
        <span className={styles.headerText}>
          <span className={styles.recordTitle}>{title}</span>
          <span className={styles.summary}>{summary}</span>
        </span>
      </AccordionHeader>
      <AccordionPanel className={styles.body}>{children}</AccordionPanel>
    </AccordionItem>
  );
}

function Facts({ facts }: { facts: [string, string][] }) {
  const styles = useStyles();
  return (
    <dl className={styles.facts}>
      {facts.map(([term, value]) => (
        <div key={term} className={styles.fact}>
          <dt className={styles.term}>{term}</dt>
          <dd className={styles.value}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Each line of the contractor's estimate against the price list, and the sums the rules make from them. */
function EstimateRecord({ found, estimate }: { found: Case; estimate: Estimate }) {
  const styles = useStyles();
  const settled = found.checklist?.conditions.find((c) => c.id === 'amount_is_right')?.status === 'established';
  return (
    <RecordRow
      target="estimate"
      title="Repair estimate"
      summary={`${estimate.contractor}, ${money(estimate.total)}, signed ${day(estimate.signed_date)}`}
    >
      <ul className={styles.lines}>
        {estimate.lines.map((line, index) => (
          <li key={index} className={styles.line}>
            <div>
              <p>{line.description}</p>
              <p className={styles.small}>
                {line.quantity} × {money(line.unit_price)} {line.unit === 'each' ? 'each' : `per ${line.unit}`}
                {line.list_high !== null && `, list high ${money(line.list_high)}`}
              </p>
              {(line.well_above || line.list_high === null) && (
                <p className={styles.flag}>
                  <span className={styles.dot} aria-hidden="true" />
                  {line.well_above ? 'Well above the price list' : 'Not on the price list, not counted'}
                </p>
              )}
            </div>
            <span>{money(line.line_total)}</span>
          </li>
        ))}
      </ul>
      <Facts
        facts={[
          ['Estimate total', money(estimate.total)],
          ['Each line at no more than the list’s high', money(estimate.counted_total)],
          [`Less the hurricane deductible of ${money(estimate.deductible)}`, money(estimate.after_deductible)],
        ]}
      />
      {!settled && <p className={styles.small}>These sums aren’t a recommendation while a line or a picture is in question.</p>}
    </RecordRow>
  );
}
