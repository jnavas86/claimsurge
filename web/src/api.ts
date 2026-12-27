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
export type Case = {
  case_id: string;
  policy_id: string;
  km_from_storm_center: number;
  policy: Policy;
  pictures: Picture[];
  answer?: { damaged: boolean; livable: boolean | null; simulated?: boolean };
  urgency: Urgency | null;
  evidence: Evidence | null;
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
