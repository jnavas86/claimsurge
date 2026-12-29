import { useEffect, useRef, useState } from 'react';
import { actAs, getRoles, type Role } from './api';
import { LimitNotice } from './LimitNotice';
import { useLinkStyles } from './links';
import { ResetDemo } from './ResetDemo';
import { ResultsScreen } from './ResultsScreen';
import { RoleScreen } from './RoleScreen';
import { RoleSwitcher } from './RoleSwitcher';
import { LoadError, LoadingPage, LoadingPill } from './states';
import { TopBar } from './TopBar';
import { Tour, TourButton } from './Tour';
import { useAddressHash } from './useAddressHash';
import { useTourState } from './useTour';

const SAVED_ROLE = 'claimsurge.role';
const FIRST_ROLE = 'adjuster';
const RESULTS = 'results'; // the results view, at #results in the address
const SEES_RESULTS = ['adjuster', 'supervisor']; // as the app allows (app/api/results.py)

export default function App() {
  const link = useLinkStyles();
  const [roles, setRoles] = useState<Role[]>();
  const [failed, setFailed] = useState(false);
  const [roleId, setRoleId] = useState(() => localStorage.getItem(SAVED_ROLE) ?? FIRST_ROLE);
  const [resets, setResets] = useState(0);
  const hash = useAddressHash();
  const [tour, setTour] = useTourState();
  const [tourAsked, setTourAsked] = useState(false); // opened from the top bar, rather than offered
  const tourButton = useRef<HTMLButtonElement>(null);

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

  /** The screens start again from the fresh data. */
  function restarted() {
    leaveCase();
    setResets((count) => count + 1);
  }

  function openTour() {
    setTourAsked(true);
    setTour((old) => ({ ...old, open: true, small: false }));
  }

  function closeTour() {
    setTour((old) => ({ ...old, open: false }));
    tourButton.current?.focus();
  }

  return (
    <>
      <TopBar
        link={
          <>
            {role && SEES_RESULTS.includes(role.id) && (
              <a href={`#${RESULTS}`} className={link.source}>
                Results →
              </a>
            )}
            <a href="/claims-system" className={link.source}>
              Claims system →
            </a>
          </>
        }
      >
        {role && <TourButton ref={tourButton} open={tour.open} onClick={tour.open ? closeTour : openTour} />}
        {/* A new count draws the screen again, from the starting data. */}
        {role && <ResetDemo onReset={restarted} />}
        {role ? <RoleSwitcher roles={roles!} current={role} onSwitch={switchRole} /> : !failed && <LoadingPill />}
      </TopBar>
      {role && tour.open && (
        <Tour
          state={tour}
          setState={setTour}
          roles={roles!}
          role={role}
          screen={`${role.id} ${hash}`}
          onSwitch={switchRole}
          onRestarted={restarted}
          onClose={closeTour}
          focusOnOpen={tourAsked}
        />
      )}
      <LimitNotice />
      {role ? (
        <Screen key={`${role.id}-${resets}`} role={role} onSwitch={switchRole} />
      ) : failed ? (
        <LoadError />
      ) : (
        <LoadingPage />
      )}
    </>
  );
}

/** The results view when the address asks for it, otherwise the role's own screen. */
function Screen({ role, onSwitch }: { role: Role; onSwitch: (roleId: string) => void }) {
  const hash = useAddressHash();
  return hash === RESULTS && SEES_RESULTS.includes(role.id) ? (
    <ResultsScreen role={role} onSwitch={onSwitch} />
  ) : (
    <RoleScreen roleId={role.id} onSwitch={onSwitch} />
  );
}

/** Drops an open case from the address, so the next screen starts at its beginning. */
function leaveCase() {
  if (window.location.hash) window.history.replaceState(null, '', window.location.pathname);
}
