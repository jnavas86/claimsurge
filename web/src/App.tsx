import { useEffect, useState } from 'react';
import { actAs, getRoles, type Role } from './api';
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
  if (role) actAs(role.id); // before the screens below ask the app for anything

  function switchRole(id: string) {
    // Choosing the current role again changes nothing on screen, so an open case stays in the address.
    if (id !== role?.id) leaveCase();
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
        {role && (
          <ResetDemo
            onReset={() => {
              leaveCase();
              setResets((count) => count + 1);
            }}
          />
        )}
        {role ? <RoleSwitcher roles={roles!} current={role} onSwitch={switchRole} /> : !failed && <LoadingPill />}
      </TopBar>
      {role ? (
        <RoleScreen key={`${role.id}-${resets}`} roleId={role.id} onSwitch={switchRole} />
      ) : failed ? (
        <LoadError />
      ) : (
        <LoadingPage />
      )}
    </>
  );
}

/** Drops an open case from the address, so the next screen starts at its beginning. */
function leaveCase() {
  if (window.location.hash) window.history.replaceState(null, '', window.location.pathname);
}
