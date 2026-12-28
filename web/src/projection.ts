import type { Results } from './api';

// The projection's arithmetic. Every input is an assumption the viewer can change. Nothing measured in the demo goes
// into it: not the minutes timed, and not the model cost per claim, since demo claims are short.

/** The assumptions as typed, so a half-typed number doesn't jump around. */
export type Assumed = {
  claims: string;
  minutesPerDay: string;
  days: string;
  adjusters: string;
  faster: string; // percent
  productionCents: string; // model cost per claim, from the production estimate
  steps: string[]; // today's minutes per claim, step by step
  newSteps: string[]; // the minutes per claim with ClaimSurge
};

export function startingAssumptions({ steps, claimsurge_steps, inputs }: Results['assumptions']): Assumed {
  return {
    claims: String(inputs.claims),
    minutesPerDay: String(inputs.adjuster_productive_minutes_per_day),
    days: String(inputs.days_to_decide),
    adjusters: String(inputs.desk_adjusters),
    faster: String(inputs.today_faster_percent),
    productionCents: String(inputs.production_model_cents_per_claim),
    steps: steps.map((step) => String(step.mid)),
    newSteps: claimsurge_steps.map((step) => String(step.minutes)),
  };
}

/** A typed number that can be used, or null. */
export const usable = (text: string, lowest: 'above zero' | 'zero or more' = 'above zero') => {
  const value = Number(text);
  const enough = lowest === 'above zero' ? value > 0 : value >= 0;
  return text.trim() && Number.isFinite(value) && enough ? value : null;
};

/** The minutes of a path's steps, or null while one of them isn't a usable number. */
function total(steps: string[]) {
  const minutes = steps.map((step) => usable(step, 'zero or more'));
  return minutes.every((each) => each !== null) ? minutes.reduce<number>((sum, each) => sum + each!, 0) : null;
}

export function project(assumed: Assumed, source: Results['assumptions']) {
  const claims = usable(assumed.claims);
  const perDay = usable(assumed.minutesPerDay);
  const days = usable(assumed.days);
  const adjusters = usable(assumed.adjusters);
  const percent = usable(assumed.faster, 'zero or more');
  const cents = usable(assumed.productionCents, 'zero or more');
  const today = total(assumed.steps);
  // Today's lowest and highest in the starting assumptions, shown beside whatever the viewer makes of it.
  const low = source.steps.reduce((sum, step) => sum + step.low, 0);
  const high = source.steps.reduce((sum, step) => sum + step.high, 0);
  const claimsurge = total(assumed.newSteps);
  const faster = today !== null && percent !== null && percent < 100 ? (today * (100 - percent)) / 100 : null;

  // Rounding up to whole adjusters, without a tiny rounding error adding one.
  const needed = (minutes: number | null) =>
    minutes !== null && claims && perDay && days ? Math.ceil((claims * minutes) / (perDay * days) - 1e-9) : null;
  const toClear = (minutes: number | null) =>
    minutes !== null && claims && perDay && adjusters ? (claims * minutes) / (perDay * adjusters) : null;

  const minutes = { today, low, high, faster, claimsurge };
  const each = (of: (value: number | null) => number | null) => ({
    today: of(today),
    low: of(low),
    high: of(high),
    faster: of(faster),
    claimsurge: of(claimsurge),
  });
  return {
    claims,
    days,
    adjusters,
    percent,
    cents,
    minutes,
    needed: each(needed),
    toClear: each(toClear),
    modelCost: claims && cents !== null ? (claims * cents) / 100 : null,
  };
}

/** 132, 2.5, 1,100. A missing number shows as a dash. */
export const figure = (value: number | null, digits = 1) =>
  value === null ? '—' : value.toLocaleString('en-US', { maximumFractionDigits: digits });

/** A time measured in seconds, in minutes. */
export const minutesText = (seconds: number) => {
  const words = seconds < 6 ? 'under 0.1' : figure(seconds / 60);
  return `${words} ${words === '1' ? 'minute' : 'minutes'}`;
};

/** Model costs are fractions of a cent for one claim and dollars for many. */
export const cost = (usd: number | null) => {
  if (usd === null) return '—';
  const small = usd < 1;
  return usd.toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
    ...(small ? { maximumSignificantDigits: 2 } : { maximumFractionDigits: 0 }),
  });
};

/** An estimate, to two figures: "About $5,300", not "$5,256". */
export const about = (usd: number | null) =>
  usd === null
    ? '—'
    : `About ${usd.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumSignificantDigits: 2 })}`;
