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
    padding: '20px 48px',
    borderBottom: `1px solid ${color.hairline}`,
    [PHONE]: { paddingLeft: '24px', paddingRight: '24px' },
  },
  brand: { display: 'flex', alignItems: 'center', gap: '10px' },
  name: { fontSize: '17px', fontWeight: 600, letterSpacing: '-0.01em' },
  madeUp: { fontSize: '12px', color: color.gray, marginLeft: '6px' },
  controls: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '20px', fontSize: '13px', color: color.gray },
});

export function TopBar({ children }: { children: ReactNode }) {
  const styles = useStyles();
  return (
    <header className={styles.bar}>
      <div className={styles.brand}>
        <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
          <circle cx="11" cy="11" r="10" fill={color.ink} />
          <path d="M6 13c2.2-.6 3-4.5 5-4.5s2.8 3.9 5 4.5" fill="none" stroke={color.white} strokeWidth="1.8" strokeLinecap="round" />
        </svg>
        <span className={styles.name}>ClaimSurge</span>
        <span className={styles.madeUp}>Demo with made-up data</span>
      </div>
      <div className={styles.controls}>{children}</div>
    </header>
  );
}
