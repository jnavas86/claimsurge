import type { Message } from './policyholderApi';

export type Role = { id: string; role: string; name: string };

// The records of the stand-in claims system, as the connector returns them.
export type Policy = {
  policy_id: string;
  holder: string;
  address: string;
  town: string;
  status: string;
  form: string;
  phone: string;
  household_size: number;
  year_built: number;
  roof_age_years: number;
  waterfront: boolean;
  coverage_a_dwelling: number;
  coverage_d_living_expense: number;
  hurricane_deductible: number;
  hurricane_deductible_pct: number;
  covers_wind: boolean;
  covers_flood: boolean;
};
export type Decision = { id: string; outcome: string; amount: number; decided_by: string; decided_at: string };
export type PaymentRequest = { id: string; amount: number; requested_at: string };
export type Claim = {
  claim_id: string;
  policy_id: string;
  loss_date: string;
  description: string;
  filed_at: string;
  decisions: Decision[];
  payment_requests: PaymentRequest[];
};

// The storm and the cases it opens, from ClaimSurge's own working store.
export type Storm = { name: string; landfall: string; category: number; homes_in_path: number; cases: number };
export type Urgency = 'Destroyed' | 'Unlivable' | 'Standard';
export type Evidence = 'Complete' | 'Incomplete';
export type CaseLine = {
  case_id: string;
  holder: string;
  address: string;
  town: string;
  storm: string;
  imagery: boolean;
  status: 'open' | 'filed' | 'closed'; // filed or closed once the policyholder has answered
  group: 'ready' | 'not_ready' | 'unchecked' | 'no_claim'; // the queue's part it belongs in
  // Filled once a filed claim's checklist has been worked.
  urgency: Urgency | null;
  evidence: Evidence | null;
  ready: 'policy_limit' | 'full' | 'advance' | 'adjuster_review' | 'none' | null;
  amount: number | null;
  why_no_amount: string | null;
  simulated: boolean; // the answer was played by the supervisor's demo control
};
export type Picture = { name: 'aerial_before' | 'aerial_after'; taken: string; url: string };

// A claim's checklist, as the rules build it (app/checklist.py).
export type ConditionStatus = 'established' | 'unsure' | 'missing';
export type Condition = {
  id: string;
  title: string;
  status: ConditionStatus;
  evidence: { source: string; detail: string }[];
};
export type Checklist = {
  conditions: Condition[];
  recommended_amount: number | null;
  amount_source: string | null;
  working: string[];
  why_no_amount: string | null;
  lines_over_price_list: string[];
  ready_for_decision: NonNullable<CaseLine['ready']>;
};
export type EstimateLine = {
  code: string;
  description: string;
  unit: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  list_high: number | null; // none when the line isn't on the price list
  well_above: boolean;
};
export type Estimate = {
  contractor: string;
  signed_date: string;
  total: number;
  lines: EstimateLine[];
  counted_total: number; // each line at no more than the price list's high
  deductible: number;
  after_deductible: number;
};
// One step of the agents' log, in words.
export type Step = {
  who: string;
  what: string;
  run: string;
  run_started: string;
  after_s: number; // seconds into its run
  seconds: number;
  cost_usd: number;
};
export type Case = {
  case_id: string;
  policy_id: string;
  storm: string;
  km_from_storm_center: number;
  policy: Policy;
  pictures: Picture[];
  messages: Message[];
  answer?: { damaged: boolean; livable: boolean | null; at: string; simulated?: boolean };
  status: CaseLine['status'];
  group: CaseLine['group'];
  urgency: Urgency | null;
  evidence: Evidence | null;
  checklist?: Checklist;
  // The records behind the checklist, the photos the policyholder sent and what the agents did.
  storm_record: { name: string; category: number; landfall: string; reach_km: number };
  statement: string | null;
  estimate: Estimate | null;
  uploads: { name: string; text: string }[];
  photos: { name: string; label: string; url: string }[];
  steps: Step[];
};

// The supervisor's demo control, which plays the sample policyholders' answers.
export type SampleAnswers = {
  connected: boolean; // the evidence agent can be called
  cases: number;
  to_play: number;
  to_do: number; // claims still to answer for or check
  checked: number;
  not_reached: number;
  cost_usd: number;
};
export type Worked = { claim: { case_id: string; holder: string; answered: boolean } | null };

// Who you're acting as in this tab, sent with each request. The app applies its access rules to that person.
let person = '';
export const actAs = (roleId: string) => {
  person = roleId;
};

/** The app said no. The message is its sentence saying why. */
export class Refused extends Error {}

export async function call(path: string, init?: RequestInit) {
  const headers = new Headers(init?.headers);
  headers.set('x-claimsurge-person', person);
  const response = await fetch(`/api/${path}`, { ...init, headers });
  if (response.status === 403) throw new Refused((await response.json()).detail);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response;
}

export const getRoles = async (): Promise<Role[]> => (await call('roles')).json();

export const getPolicies = async (): Promise<Policy[]> => (await call('claims-system/policies')).json();

export const getClaims = async (): Promise<Claim[]> => (await call('claims-system/claims')).json();

export const getStorm = async (): Promise<Storm> => (await call('storm')).json();

export const loadStorm = async (): Promise<Storm> => (await call('storm', { method: 'POST' })).json();

export const getCases = async (): Promise<CaseLine[]> => (await call('cases')).json();

export const getCase = async (caseId: string): Promise<Case> =>
  (await call(`cases/${encodeURIComponent(caseId)}`)).json();

export const resetDemo = async () => {
  await call('reset', { method: 'POST' });
};

export const getSampleAnswers = async (): Promise<SampleAnswers> => (await call('demo/sample-answers')).json();

export const workOnNextSampleAnswer = async (after: string): Promise<Worked> =>
  (await call(`demo/sample-answers?after=${encodeURIComponent(after)}`, { method: 'POST' })).json();
