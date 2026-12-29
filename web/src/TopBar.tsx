import { makeStyles } from '@fluentui/react-components';
import type { ReactNode } from 'react';
import { color, PHONE } from './theme';

const useStyles = makeStyles({
  bar: {
    display: 'flex',
    flexWrap: 'wrap',
    gap: '16px',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: '20px var(--page-side, 48px)',
    borderBottom: `1px solid ${color.hairline}`,
    [PHONE]: { paddingLeft: '24px', paddingRight: '24px' },
  },
  // Takes the free space, so the link and controls stay at the right. On a phone the note wraps under the name.
  brand: { display: 'flex', flexWrap: 'wrap', flex: '1 1 0', alignItems: 'center', columnGap: '16px' },
  product: { display: 'flex', alignItems: 'center', gap: '10px' },
  name: { fontSize: '17px', fontWeight: 600, letterSpacing: '-0.01em' },
  madeUp: { fontSize: '12px', color: color.gray },
  controls: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '20px', fontSize: '13px', color: color.gray, [PHONE]: { gap: '8px' } },
});

export function TopBar({
  children,
  link,
  name = 'ClaimSurge',
  note = 'Demo with made-up data',
  mark = true,
}: {
  children?: ReactNode;
  link?: ReactNode; // a way to the other system, kept on the first line
  name?: string;
  note?: string;
  mark?: boolean; // the ClaimSurge mark, left off the stand-in insurer system
}) {
  const styles = useStyles();
  return (
    <header className={styles.bar}>
      <div className={styles.brand}>
        <div className={styles.product}>
          {mark && (
            <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
              <circle cx="11" cy="11" r="10" fill={color.ink} />
              <path d="M6 13c2.2-.6 3-4.5 5-4.5s2.8 3.9 5 4.5" fill="none" stroke={color.white} strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          )}
          <span className={styles.name}>{name}</span>
        </div>
        <span className={styles.madeUp}>{note}</span>
      </div>
      {link}
      {children && <div className={styles.controls}>{children}</div>}
    </header>
  );
}
