import { useSyncExternalStore } from 'react';
import { workOnNextSampleAnswer } from './api';

// The supervisor's demo control works through the sample claims one request at a time. The loop lives here, not in
// a screen, so it carries on while you switch to the adjuster to watch the queue fill.
export type Run = { running: boolean; done: number; total: number; latest: string; failed: number; error: boolean };

const IDLE: Run = { running: false, done: 0, total: 0, latest: '', failed: 0, error: false };

let run = IDLE;
let generation = 0; // a reset moves on, so an older loop stops
const listeners = new Set<() => void>();

function show(next: Run) {
  run = next;
  listeners.forEach((listener) => listener());
}

export async function playSampleAnswers(total: number) {
  if (run.running) return;
  const mine = ++generation;
  show({ ...IDLE, running: true, total });
  let after = '';
  let unanswered = 0;
  try {
    // Three claims in a row without an answer mean the evidence agent is down, so it stops asking.
    while (unanswered < 3) {
      const { claim } = await workOnNextSampleAnswer(after);
      if (mine !== generation) return;
      if (!claim) break;
      after = claim.case_id;
      unanswered = claim.answered ? 0 : unanswered + 1;
      show({ ...run, done: run.done + 1, latest: claim.holder, failed: run.failed + (claim.answered ? 0 : 1) });
    }
    show({ ...run, running: false });
  } catch {
    if (mine === generation) show({ ...run, running: false, error: true });
  }
}

/** Stops the loop and forgets how it went, before a reset. */
export function forgetSampleAnswers() {
  generation++;
  show(IDLE);
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export const useSampleAnswers = () => useSyncExternalStore(subscribe, () => run);
