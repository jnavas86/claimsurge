import { useEffect, useState } from 'react';
import { afterRequest, getTour, type TourStatus } from './api';

// Where the viewer is in the guided tour, kept in this browser so it survives a reload. Nothing about the demo itself
// is kept here: what's done comes from the app (app/tour.py).
export type TourState = {
  open: boolean;
  at: number; // 0 is the opening, 1 to 14 a step, 15 the closing
  small: boolean; // the bottom sheet shrunk to one line
};

const SAVED = 'claimsurge.tour';
// A side panel on a screen with room for it, otherwise a bottom sheet.
export const DOCKED = '(min-width: 1000px)';
const WHILE_WORKING_MS = 4000;

function load(): TourState {
  try {
    const saved = JSON.parse(localStorage.getItem(SAVED)!) as TourState | null;
    if (saved) return saved;
  } catch {
    // Something else under the key: start over.
  }
  return { open: true, at: 0, small: false }; // offered once, on a first visit
}

export function useTourState() {
  const [state, setState] = useState(load);
  useEffect(() => localStorage.setItem(SAVED, JSON.stringify(state)), [state]);
  return [state, setState] as const;
}

export function useMedia(query: string) {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const media = window.matchMedia(query);
    const changed = () => setMatches(media.matches);
    media.addEventListener('change', changed);
    changed();
    return () => media.removeEventListener('change', changed);
  }, [query]);
  return matches;
}

/** Which steps are done, read again after anything the screens ask of the app, when the tab comes back into view, when
 * `key` changes and, while the agents work, every few seconds. */
export function useTourStatus(key: string) {
  const [status, setStatus] = useState<TourStatus>();
  const [again, setAgain] = useState(0);

  useEffect(() => {
    let timer = 0;
    // A screen loading makes several requests, so they're answered together.
    const soon = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => setAgain((count) => count + 1), 300);
    };
    const shown = () => {
      if (!document.hidden) soon();
    };
    const stop = afterRequest(soon);
    document.addEventListener('visibilitychange', shown);
    return () => {
      stop();
      document.removeEventListener('visibilitychange', shown);
      window.clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    let stopped = false;
    getTour().then(
      (next) => !stopped && setStatus(next),
      () => undefined, // the panel keeps what it showed
    );
    return () => {
      stopped = true;
    };
  }, [key, again]);

  useEffect(() => {
    if (!status?.working) return;
    const timer = window.setInterval(() => !document.hidden && setAgain((count) => count + 1), WHILE_WORKING_MS);
    return () => window.clearInterval(timer);
  }, [status?.working]);

  return status;
}
