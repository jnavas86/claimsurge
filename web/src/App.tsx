import { useEffect, useState } from 'react';
import { getRoles, type Role } from './api';
import { useLinkStyles } from './links';
import { ResetDemo } from './ResetDemo';
import { RoleScreen } from './RoleScreen';
import { RoleSwitcher } from './RoleSwitcher';
import { LoadError, LoadingPage, LoadingPill } from './states';
import { TopBar } from './TopBar';

const SAVED_ROLE = 'claimsurge.role';
const FIRST_ROLE = 'adjuster';

export default function App() {
  const link = useLinkStyles();
  const [roles, setRoles] = useState<Role[]>();
  const [failed, setFailed] = useState(false);
  const [roleId, setRoleId] = useState(() => localStorage.getItem(SAVED_ROLE) ?? FIRST_ROLE);
  const [resets, setResets] = useState(0);

  useEffect(() => {
    getRoles().then(setRoles, () => setFailed(true));
  }, []);

  const role = roles?.find((r) => r.id === roleId) ?? roles?.find((r) => r.id === FIRST_ROLE);

  function switchRole(id: string) {
    setRoleId(id);
    localStorage.setItem(SAVED_ROLE, id);
  }

  return (
    <>
      <TopBar
        link={
          <a href="/claims-system" className={link.source}>
            Claims system →
          </a>
        }
      >
        {/* A new count draws the screen again, from the starting data. */}
        {role && <ResetDemo onReset={() => setResets((count) => count + 1)} />}
        {role ? <RoleSwitcher roles={roles!} current={role} onSwitch={switchRole} /> : !failed && <LoadingPill />}
      </TopBar>
      {role ? <RoleScreen key={`${role.id}-${resets}`} roleId={role.id} /> : failed ? <LoadError /> : <LoadingPage />}
    </>
  );
}
