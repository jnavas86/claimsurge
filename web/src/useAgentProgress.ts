import { useEffect } from 'react';
import { getProgress, Refused, type Case } from './api';

// How often an open claim asks for the agents' new steps: every second while they work, and every 2 seconds
// otherwise, so work that starts while the claim is on screen shows up at once. Not at all while the tab is hidden.
const WORKING_MS = 1000;
const IDLE_MS = 2000;

/** Adds each new step to the open claim as the agents log it, without opening the claim again. When they start or
 * finish, `reload` reads the whole claim, so what arrived, the checklist and the recommendation catch up. */
export function useAgentProgress(found: Case | undefined, update: (next: Case) => void, reload: () => Promise<void>) {
  useEffect(() => {
    if (!found) return;
    const claim = found;
    const wait = claim.working ? WORKING_MS : IDLE_MS;
    let stopped = false;
    let timer = 0;

    async function ask() {
      if (!document.hidden) {
        try {
          const next = await getProgress(claim.case_id, claim.steps.length);
          if (stopped) return;
          const started = next.working && !claim.working;
          const finished = !next.working && (claim.working || next.steps.length > 0);
          if (started || finished || next.count < claim.steps.length) {
            await reload(); // a shorter log means the demo was reset
          } else if (next.steps.length || next.now?.what !== claim.now?.what) {
            update({ ...claim, now: next.now, steps: [...claim.steps, ...next.steps] });
          }
        } catch (error) {
          if (error instanceof Refused) return; // the adjuster's access ended
        }
      }
      if (!stopped) timer = window.setTimeout(ask, wait);
    }

    timer = window.setTimeout(ask, wait);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [found]);
}
