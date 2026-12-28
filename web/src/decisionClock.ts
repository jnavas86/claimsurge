import { useEffect } from 'react';

// How long the desk adjuster spends on a claim (capability 10). The clock runs while the claim is open in the
// decision view, and counts only time the page is showing and in use: after 2 minutes without the mouse, keyboard or
// touch it stops until the next one, and a hidden page doesn't count. Time adds up across visits, and each decision
// sends the total so far, so the last decision on a claim sets its number (app/results.py). Kept in the browser.

const IDLE_LIMIT_MS = 2 * 60 * 1000;
const IN_USE = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'scroll', 'touchstart'] as const;

type Running = { caseId: string; key: string; since: number | null }; // since: null while the page is hidden
let running: Running | undefined;

const spent = (key: string) => Number(localStorage.getItem(key) ?? 0);

/** Adds the time since the last sign of use, never more than the idle limit. */
function count() {
  if (!running || running.since === null) return;
  const now = Date.now();
  localStorage.setItem(running.key, String(spent(running.key) + Math.min(now - running.since, IDLE_LIMIT_MS)));
  running.since = now;
}

/** Runs the clock while `claim` is open. A new storm's cases start from zero, since they open at a new time. */
export function useDecisionClock(claim: { case_id: string; opened_at: string } | undefined) {
  const caseId = claim?.case_id;
  const key = claim && `claimsurge.time.${claim.case_id}.${claim.opened_at}`;
  useEffect(() => {
    if (!caseId || !key) return;
    running = { caseId, key, since: document.hidden ? null : Date.now() };
    // Once a second is enough: the next sign of use counts what this one leaves out.
    const used = () => {
      if (running?.since != null && Date.now() - running.since >= 1000) count();
    };
    const shown = () => {
      if (!running) return;
      if (document.hidden) {
        count();
        running.since = null;
      } else {
        running.since = Date.now();
      }
    };
    IN_USE.forEach((event) => window.addEventListener(event, used, { capture: true, passive: true }));
    document.addEventListener('visibilitychange', shown);
    window.addEventListener('pagehide', count);
    return () => {
      count();
      running = undefined;
      IN_USE.forEach((event) => window.removeEventListener(event, used, { capture: true }));
      document.removeEventListener('visibilitychange', shown);
      window.removeEventListener('pagehide', count);
    };
  }, [caseId, key]);
}

/** The seconds spent on the open claim so far, to send with a decision. Nothing for a claim that isn't open. */
export function secondsOn(caseId: string) {
  if (running?.caseId !== caseId) return 0;
  count();
  return spent(running.key) / 1000;
}
