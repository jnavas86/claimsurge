import { AdjusterScreen } from './AdjusterScreen';
import { PolicyholderScreen } from './PolicyholderScreen';
import { SiuScreen } from './SiuScreen';
import { SupervisorScreen } from './SupervisorScreen';

export function RoleScreen({ roleId, onSwitch }: { roleId: string; onSwitch: (roleId: string) => void }) {
  if (roleId.startsWith('policyholder')) return <PolicyholderScreen />; // Marisol Vega's phone or Lucia Ibarra's
  if (roleId === 'supervisor') return <SupervisorScreen onSwitch={onSwitch} />;
  if (roleId === 'siu') return <SiuScreen />;
  return <AdjusterScreen onSwitch={onSwitch} />;
}
