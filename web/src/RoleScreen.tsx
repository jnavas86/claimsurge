import { makeStyles, mergeClasses } from '@fluentui/react-components';
import { color, PHONE } from './theme';

// What each role will see. Until a screen is built, it shows one sentence on what will appear and why.
type Section = { title: string; empty: string };

const SCREENS: Record<string, Section & { side?: Section }> = {
  policyholder: {
    title: 'Your claim',
    empty: 'Messages about your claim will appear here after a storm reaches your home.',
  },
  adjuster: {
    title: 'Your claims',
    empty: 'Claims assigned to you will appear here, most urgent first, once the storm is loaded.',
    side: {
      title: 'What the agents did',
      empty: 'Each step the agents take on your claims will appear here as they work.',
    },
  },
  supervisor: {
    title: 'Requests to decide',
    empty: 'Drone flights and site visits above the spending limit will appear here when an agent asks for one.',
  },
  siu: {
    title: 'Claims held for review',
    empty: 'A claim will appear here when the agents find a pattern across claims that needs your review.',
  },
};

export const usePageStyles = makeStyles({
  // Two columns on a wide screen. On a narrow one the second column moves below the first.
  page: {
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'flex-start',
    gap: '64px',
    maxWidth: '1280px',
    marginLeft: 'auto',
    marginRight: 'auto',
    padding: '48px 48px 72px',
    [PHONE]: { paddingLeft: '24px', paddingRight: '24px' },
  },
  // The policyholder reads on a phone, so this view is one column at phone width.
  phone: { maxWidth: '390px' },
  main: { flex: '999 1 600px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '10px' },
  side: { flex: '1 1 360px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '8px' },
  title: { fontSize: '40px', fontWeight: 500, letterSpacing: '-0.025em', lineHeight: '1.1' },
  section: { fontSize: '20px', fontWeight: 500, letterSpacing: '-0.01em' },
  empty: { color: color.gray },
});

export function RoleScreen({ roleId }: { roleId: string }) {
  const styles = usePageStyles();
  const screen = SCREENS[roleId];

  return (
    <main className={mergeClasses(styles.page, roleId === 'policyholder' && styles.phone)}>
      <div className={styles.main}>
        <h1 className={styles.title}>{screen.title}</h1>
        <p className={styles.empty}>{screen.empty}</p>
      </div>
      {screen.side && (
        <aside className={styles.side}>
          <h2 className={styles.section}>{screen.side.title}</h2>
          <p className={styles.empty}>{screen.side.empty}</p>
        </aside>
      )}
    </main>
  );
}
