import { useEffect, useState } from 'react';

/** Reads from the app when the screen opens, and again on retry. */
export function useLoad<T>(load: () => Promise<T>, key = '') {
  const [state, setState] = useState<{ key: string; data?: T; failed?: boolean }>({ key });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let stopped = false;
    setState({ key });
    load().then(
      (data) => !stopped && setState({ key, data }),
      () => !stopped && setState({ key, failed: true }),
    );
    return () => {
      stopped = true;
    };
  }, [key, attempt]);

  // What was read for another key is never shown.
  const current = state.key === key ? state : { key };
  return {
    data: current.data,
    failed: current.failed,
    setData: (data: T) => setState({ key, data }),
    retry: () => setAttempt((count) => count + 1),
  };
}
