import { mergeClasses } from '@fluentui/react-components';
import { AdjusterScreen } from './AdjusterScreen';
import { usePageStyles } from './pageStyles';
import { SupervisorScreen } from './SupervisorScreen';

// What these roles will see. Until a screen is built, it shows one sentence on what will appear and why.
const SCREENS: Record<string, { title: string; empty: string }> = {
  policyholder: {
    title: 'Your claim',
    empty: 'Messages about your claim will appear here after a storm reaches your home.',
  },
  siu: {
    title: 'Claims held for review',
    empty: 'A claim will appear here when the agents find a pattern across claims that needs your review.',
  },
};

export function RoleScreen({ roleId, onSwitch }: { roleId: string; onSwitch: (roleId: string) => void }) {
  const styles = usePageStyles();

  if (roleId === 'adjuster') return <AdjusterScreen onSwitch={onSwitch} />;
  if (roleId === 'supervisor') return <SupervisorScreen onSwitch={onSwitch} />;

  const screen = SCREENS[roleId];
  return (
    <main className={mergeClasses(styles.page, roleId === 'policyholder' && styles.phone)}>
      <div className={styles.main}>
        <h1 className={styles.title}>{screen.title}</h1>
        <p className={styles.empty}>{screen.empty}</p>
      </div>
    </main>
  );
}
