import { makeStyles, shorthands } from '@fluentui/react-components';
import type { Case, Checklist, Condition, ConditionStatus } from './api';
import { usePageStyles } from './pageStyles';
import { SourceLink, sourceOf, type Target } from './sources';
import { color, PHONE } from './theme';

const STATUS: Record<ConditionStatus, { word: string; color: string }> = {
  established: { word: 'Established', color: color.green },
  unsure: { word: 'Unsure', color: color.amber },
  missing: { word: 'Missing', color: color.red },
};

// design.md's row: a dot, a title, the status word at the right, and below the title each source's facts with
// their link. On a phone the facts take the status's column too, so they keep the width.
const useStyles = makeStyles({
  section: { scrollMarginTop: '24px' },
  list: { listStyleType: 'none', margin: 0, padding: 0, marginTop: '8px' },
  row: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr) auto',
    gridTemplateAreas: '"dot title status" ". sources ."',
    columnGap: '16px',
    rowGap: '4px',
    alignContent: 'start',
    padding: '20px 0',
    borderBottom: `1px solid ${color.hairline}`,
    [PHONE]: { gridTemplateAreas: '"dot title status" ". sources sources"' },
  },
  dot: { gridArea: 'dot', width: '10px', height: '10px', marginTop: '7px', ...shorthands.borderRadius('999px') },
  title: { gridArea: 'title', margin: 0, fontSize: '16px', fontWeight: 500 },
  status: { gridArea: 'status', fontSize: '13px', color: color.gray },
  // Each source's facts and its link are set apart from the next, so a link reads as belonging to the facts above.
  sources: { gridArea: 'sources', display: 'flex', flexDirection: 'column', gap: '12px' },
  source: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '4px' },
  // Lines stay under about 80 characters, to read easily.
  detail: { maxWidth: '72ch', fontSize: '14px', color: color.gray, overflowWrap: 'anywhere' },
  // A marked upload, as a status: a dot and words. Under it, its words as a quotation.
  marked: { display: 'flex', alignItems: 'center', gap: '10px', fontSize: '14px', overflowWrap: 'anywhere' },
  markDot: { flexShrink: 0, width: '10px', height: '10px', backgroundColor: color.amber, ...shorthands.borderRadius('999px') },
  quote: {
    margin: 0,
    maxWidth: '72ch',
    paddingLeft: '16px',
    borderLeft: `2px solid ${color.outline}`,
    fontSize: '14px',
    overflowWrap: 'anywhere',
  },
});

/** The evidence of one condition, with each source's facts together above its link. */
function bySource(evidence: Condition['evidence']) {
  const groups: { source: string; items: Condition['evidence'] }[] = [];
  for (const item of evidence) {
    const last = groups[groups.length - 1];
    if (last?.source === item.source) last.items.push(item);
    else groups.push({ source: item.source, items: [item] });
  }
  return groups;
}

/** Words the evidence agent quoted from what was sent: each file holding them marked suspicious, then the words as a
 * quotation (capability 9). */
function Quoted({ quoted, files }: { quoted: string; files: string[] }) {
  const styles = useStyles();
  return (
    <>
      {files.map((file) => (
        <p key={file} className={styles.marked}>
          <span className={styles.markDot} aria-hidden="true" />
          Suspicious upload: {file}
        </p>
      ))}
      <p className={styles.detail}>It says:</p>
      <blockquote className={styles.quote}>“{quoted}”</blockquote>
    </>
  );
}

export function WhatMustBeTrue({ found, list, onShow }: { found: Case; list: Checklist; onShow: (to: Target) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  return (
    <section id="record-checklist" tabIndex={-1} className={styles.section} aria-labelledby="must-title">
      <h2 id="must-title" className={page.section}>
        What must be true
      </h2>
      <ul className={styles.list}>
        {list.conditions.map((condition) => (
          <li
            key={condition.id}
            className={styles.row}
            data-tour={condition.evidence.some((item) => item.quoted) ? 'suspicious' : undefined}
          >
            <span className={styles.dot} style={{ backgroundColor: STATUS[condition.status].color }} aria-hidden="true" />
            <h3 className={styles.title}>{condition.title}</h3>
            <span className={styles.status}>{STATUS[condition.status].word}</span>
            <div className={styles.sources}>
              {bySource(condition.evidence).map((group, index) => (
                <div key={index} className={styles.source}>
                  {group.items.map((item) =>
                    item.quoted ? (
                      <Quoted key={item.detail} quoted={item.quoted} files={item.files ?? []} />
                    ) : (
                      <p key={item.detail} className={styles.detail}>
                        {item.detail}
                      </p>
                    ),
                  )}
                  <SourceLink source={sourceOf(group.source, found)} onShow={onShow} />
                </div>
              ))}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
