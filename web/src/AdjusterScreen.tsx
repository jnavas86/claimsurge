import { createCustomFocusIndicatorStyle, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useEffect, useRef, useState } from 'react';
import { getCases, type CaseLine } from './api';
import { CaseView } from './CaseView';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { ScreenError } from './states';
import { color } from './theme';
import { useLoad } from './useLoad';

const useStyles = makeStyles({
  gray: { color: color.gray },
  list: { listStyleType: 'none', margin: 0, padding: 0, marginTop: '8px' },
  // The design's row, as one link: a title, its detail lines and a hairline below.
  row: {
    display: 'flex',
    flexDirection: 'column',
    gap: '4px',
    padding: '20px 0',
    borderBottom: `1px solid ${color.hairline}`,
    color: color.ink,
    textDecorationLine: 'none',
    ':hover > span:first-child': { textDecorationLine: 'underline' },
    ...createCustomFocusIndicatorStyle({
      outlineStyle: 'solid',
      outlineWidth: '2px',
      outlineColor: color.ink,
      outlineOffset: '2px',
      ...shorthands.borderRadius('16px'),
    }),
  },
  name: { fontSize: '16px', fontWeight: 500 },
  detail: { fontSize: '14px', color: color.gray },
  small: { fontSize: '13px', color: color.gray },
  block: { height: '64px', marginBottom: '16px', ...shorthands.borderRadius('16px') },
});

/** The case named after the # in the address, so the back button returns to the list. */
function useCaseInAddress() {
  const [caseId, setCaseId] = useState(() => window.location.hash.slice(1));
  useEffect(() => {
    const changed = () => setCaseId(window.location.hash.slice(1));
    window.addEventListener('hashchange', changed);
    return () => window.removeEventListener('hashchange', changed);
  }, []);
  return caseId;
}

export function AdjusterScreen({ onSwitch }: { onSwitch: (roleId: string) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const { data: cases, failed, retry } = useLoad(getCases);
  const caseId = useCaseInAddress();
  const listPosition = useRef(0);

  // A case opens at its top, and going back returns to the same place in the list.
  useEffect(() => {
    window.scrollTo(0, caseId ? 0 : listPosition.current);
  }, [caseId]);

  return (
    <main className={page.page} aria-busy={!caseId && !cases && !failed}>
      {caseId ? (
        <CaseView caseId={caseId} />
      ) : (
        <div className={page.main}>
          <h1 className={page.title}>Your claims</h1>
          {failed ? (
            <ScreenError message="The cases couldn’t be read." onRetry={retry} />
          ) : !cases ? (
            <Skeleton aria-label="Loading">
              {[1, 2, 3].map((block) => (
                <SkeletonItem key={block} className={styles.block} />
              ))}
            </Skeleton>
          ) : cases.length ? (
            <>
              <p className={styles.gray}>
                {cases.length} cases are open for {cases[0].storm}.
              </p>
              <ul className={styles.list} onClick={() => (listPosition.current = window.scrollY)}>
                {cases.map((line) => (
                  <Row key={line.case_id} line={line} />
                ))}
              </ul>
            </>
          ) : (
            <NoStorm onSwitch={onSwitch} />
          )}
        </div>
      )}
      <aside className={page.side}>
        <h2 className={page.section}>What the agents did</h2>
        <p className={page.empty}>Each step the agents take on your claims will appear here as they work.</p>
      </aside>
    </main>
  );
}

function NoStorm({ onSwitch }: { onSwitch: (roleId: string) => void }) {
  const styles = useStyles();
  const link = useLinkStyles();
  return (
    <>
      <p className={styles.gray}>No storm is loaded yet. The supervisor loads it, and its cases then appear here.</p>
      <button type="button" className={mergeClasses(link.source, link.button)} onClick={() => onSwitch('supervisor')}>
        Switch to the supervisor →
      </button>
    </>
  );
}

function Row({ line }: { line: CaseLine }) {
  const styles = useStyles();
  return (
    <li>
      <a href={`#${line.case_id}`} className={styles.row}>
        <span className={styles.name}>{line.holder}</span>
        <span className={styles.detail}>
          {line.address}, {line.town}
        </span>
        <span className={styles.small}>
          {line.case_id} · {line.imagery ? 'Aerial imagery received' : 'Aerial imagery not received yet'}
        </span>
      </a>
    </li>
  );
}
