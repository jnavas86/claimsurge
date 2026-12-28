import { useSyncExternalStore } from 'react';

// The app says on every reply when the agents have stopped at the day's limit on model use, so no screen has to ask.
let limit = ''; // the day's limit in US dollars while it's reached, otherwise empty
const listeners = new Set<() => void>();

export function noteModelLimit(response: Response) {
  const now = response.headers.get('x-claimsurge-model-limit') ?? '';
  if (now === limit) return;
  limit = now;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export const useModelLimit = () => useSyncExternalStore(subscribe, () => limit);
