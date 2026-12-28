import { mergeClasses } from '@fluentui/react-components';
import { AdjusterScreen } from './AdjusterScreen';
import { usePageStyles } from './pageStyles';
import { PolicyholderScreen } from './PolicyholderScreen';
import { SupervisorScreen } from './SupervisorScreen';

// What these roles will see. Until a screen is built, it shows one sentence on what will appear and why.
const SCREENS: Record<string, { title: string; empty: string }> = {
  siu: {
    title: 'Claims held for review',
    empty: 'A claim will appear here when the agents find a pattern across claims that needs your review.',
  },
};

export function RoleScreen({ roleId, onSwitch }: { roleId: string; onSwitch: (roleId: string) => void }) {
  const styles = usePageStyles();

  if (roleId.startsWith('policyholder')) return <PolicyholderScreen />; // Marisol Vega's phone or Lucia Ibarra's
  if (roleId === 'adjuster') return <AdjusterScreen onSwitch={onSwitch} />;
  if (roleId === 'supervisor') return <SupervisorScreen onSwitch={onSwitch} />;

  const screen = SCREENS[roleId];
  return (
    <main className={styles.page}>
      <div className={styles.main}>
        <h1 className={styles.title}>{screen.title}</h1>
        <p className={styles.empty}>{screen.empty}</p>
      </div>
    </main>
  );
}
