import { useEffect, useState } from 'react';

/** Reads from the app when the screen opens, on retry, and when `refresh` changes, keeping what's on screen. */
export function useLoad<T>(load: () => Promise<T>, key = '', refresh: string | number = '') {
  const [state, setState] = useState<{ key: string; data?: T; failed?: boolean; error?: unknown }>({ key });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let stopped = false;
    // A new key starts from loading. Reading the same thing again keeps it on screen meanwhile.
    const shown = (old: typeof state) => old.key === key && old.data !== undefined;
    setState((old) => (shown(old) ? old : { key }));
    load().then(
      (data) => !stopped && setState({ key, data }),
      (error) => !stopped && setState((old) => (shown(old) ? old : { key, failed: true, error })),
    );
    return () => {
      stopped = true;
    };
  }, [key, attempt, refresh]);

  // What was read for another key is never shown.
  const current = state.key === key ? state : { key };
  return {
    data: current.data,
    failed: current.failed,
    error: current.error,
    setData: (data: T) => setState({ key, data }),
    retry: () => setAttempt((count) => count + 1),
  };
}
