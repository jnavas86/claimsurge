import { secondsOn } from './decisionClock';
import { noteModelLimit } from './modelLimit';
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
  roof_sqft: number;
  roof_age_years: number;
  waterfront: boolean;
  coverage_a_dwelling: number;
  coverage_d_living_expense: number;
  hurricane_deductible: number;
  hurricane_deductible_pct: number;
  covers_wind: boolean;
  covers_flood: boolean;
};
export type Decision = {
  id: string;
  kind: string;
  outcome: string;
  amount: number;
  recommended_amount: number | null;
  reason: string;
  documents: string[];
  decided_by: string;
  decided_at: string;
};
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
  group: 'ready' | 'not_ready' | 'unchecked' | 'sent_back' | 'decided' | 'no_claim'; // the queue's part it belongs in
  // Filled once a filed claim's checklist has been worked.
  urgency: Urgency | null;
  evidence: Evidence | null;
  // What the advance waits for while no picture shows why the home can't be lived in: a photo, or a call once the
  // policyholder says they have none.
  evidence_note: string | null;
  advance_picture: 'needed' | 'none' | null;
  ready: 'policy_limit' | 'full' | 'advance' | 'adjuster_review' | 'none' | null;
  amount: number | null;
  why_no_amount: string | null;
  // The payments still to decide, the ones approved, and the latest reason something was sent back.
  waiting: { kind: PaymentKind; amount: number | null }[];
  approved: { kind: PaymentKind; amount: number }[];
  sent_back: string | null;
  // An advance waiting for a decision, with the checks a batch approval needs (app/batch.py).
  advance: { amount: number; source: string; checks: { title: string; passed: boolean; detail: string }[] } | null;
  // An SIU review on the claim (app/siu_review.py).
  siu_review: { status: ReviewStatus; due_at: string; escalated_at: string | null } | null;
  // Which count above the list it's in, at most one, and the days left to pay or deny it (app/claim_queue.py).
  count: 'ready' | 'waiting_on_policyholder' | 'sent_back' | 'decided' | null;
  days_left: number | null; // below zero past the 60 days
  notice_day: string | null; // when the insurer was told of the claim
  notice_made_up: boolean;
  simulated: boolean; // the answer was played by the supervisor's demo control
  prepared_earlier: string | null; // when the same agents worked it before the demo, if this is their work
  // What the work prepared earlier shows, while it can still be put on this claim.
  prepared_version: Pick<CaseLine, 'urgency' | 'waiting'> | null;
};
export type Picture = { name: 'aerial_before' | 'aerial_after'; taken: string; url: string };

// A claim's checklist, as the rules build it (app/checklist.py).
export type ConditionStatus = 'established' | 'unsure' | 'missing';
export type Condition = {
  id: string;
  title: string;
  status: ConditionStatus;
  // Where the evidence agent quoted words from: those words, and the uploaded files that hold them.
  evidence: { source: string; detail: string; quoted?: string; files?: string[] }[];
};
export type Checklist = {
  conditions: Condition[];
  recommended_amount: number | null;
  amount_source: string | null;
  working: string[];
  why_no_amount: string | null;
  why_no_advance: string | null; // a home that can't be lived in, with nothing that shows why
  advance_picture?: 'needed' | 'none';
  lines_over_price_list: string[];
  ready_for_decision: NonNullable<CaseLine['ready']>;
};

// What an adjuster decides (app/decisions.py): each payment on its own.
export type PaymentKind = 'advance' | 'repair' | 'limit' | 'coverage';
export type Payment = {
  kind: PaymentKind;
  amount: number | null; // none for a coverage question
  source: string | null;
  rule: string | null; // the rule a fast payment relies on
  warning?: string; // an advance with no picture of why: call before deciding
  // held: an SIU review holds the estimate it relies on. unpaid: approved, but the payment request didn't arrive.
  state: 'waiting' | 'held' | 'sent_back' | 'approved' | 'unpaid';
};
export type Decided = {
  id: string;
  kind: PaymentKind;
  outcome: 'approved' | 'sent back';
  amount: number;
  recommended_amount: number | null;
  reason: string;
  decided_by: string;
  decided_at: string;
  payment_requested: boolean;
  payment_requested_at: string | null;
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
  decided_by: 'rule' | 'agent';
  // On the assistant's answers: who asked, what, and in a word or two what it did.
  question: { by: string; text: string; reply: string } | null;
  what: string;
  why: string | null; // the reason of whoever decided it
  run: string;
  run_started: string;
  after_s: number; // seconds into its run
  seconds: number;
  cost_usd: number;
};
// The adjuster's questions about the claim and the assistant's answers (app/assistant_run.py).
export type Part = { text: string; source: string | null }; // a source as the checklist names them
export type Turn = {
  id: string;
  at: string;
  question: string;
  kind: string;
  parts: Part[];
  offer: string | null; // something she can have the assistant do next
  reports: { at: string; parts: Part[] }[]; // what came back since, for what it asked the policyholder
};
// What the agents are doing now, while they work on a claim.
export type Now = { who: string; what: string };
export type Progress = {
  working: boolean;
  now: Now | null;
  steps: Step[]; // the ones after those already read
  count: number; // all of them
};
export type Case = {
  case_id: string;
  policy_id: string;
  storm: string;
  km_from_storm_center: number;
  opened_at: string;
  policy: Policy;
  pictures: Picture[];
  messages: (Message & { photos?: string[] })[]; // photos: the names of those the policyholder sent with it
  first_contact_at?: string; // when the first message was put on the case
  answer?: { damaged: boolean; livable: boolean | null; at: string; simulated?: boolean };
  status: CaseLine['status'];
  group: CaseLine['group'];
  urgency: Urgency | null;
  evidence: Evidence | null;
  evidence_note: string | null;
  checklist?: Checklist;
  // The records behind the checklist, the photos the policyholder sent and what the agents did.
  storm_record: { name: string; category: number; landfall: string; reach_km: number };
  statement: string | null;
  estimate: Estimate | null;
  uploads: { name: string; text: string }[];
  photos: { name: string; label: string; url: string }[];
  steps: Step[];
  working: boolean; // the agents are working on the claim
  now: Now | null;
  payments: Payment[];
  decisions: Decided[];
  filed_at: string | null; // when the claim was filed in the claims system
  askable: boolean; // the rules would let the policyholder be asked for something
  conversation: Turn[];
  siu_review?: CaseReview;
};

// An SIU review (app/siu_review.py). A claim carries what its adjuster may see: never the investigator's notes.
export type ReviewStatus = 'open' | 'cleared' | 'confirmed';
export type CaseReview = {
  id: string;
  status: ReviewStatus;
  contractor: string;
  opened_at: string;
  due_at: string;
  escalated_at: string | null;
  evidence: string; // what the rule found, in words
  outcome: { at: string; by: string; finding?: string } | null; // the finding only once confirmed
};
// What the supervisor is told: overdue and confirmed reviews, without notes.
export type ReviewNotice = {
  id: string;
  contractor: string;
  status: ReviewStatus;
  claims: string[];
  evidence: string;
  opened_at: string;
  due_at: string;
  escalated_at: string | null;
  finding: string | null;
  decided_at: string | null;
  decided_by: string | null;
};
// What the investigator sees of one linked claim.
export type ReviewClaim = {
  case_id: string;
  holder: string;
  address: string;
  town: string;
  roof_sqft: number;
  charged_sqft: number | null;
  total: number;
  signed_date: string;
  lines: { code: string; description: string; unit: string; quantity: number; unit_price: number }[];
  house: { damage: string; seen: string } | null; // what the evidence agent saw
  photos_seen: { name: string; seen: string; shows_storm_damage: boolean }[];
  statement: string | null;
  pictures: Picture[];
  photos: { name: string; label: string; url: string }[];
  approved: { amount: number; by: string; at: string } | null; // its repair or limit, approved before
  second_estimate: { at: string; sent: boolean } | null;
  held: boolean; // false for one an earlier review covered, or approved before this one
};
export type Review = {
  id: string;
  contractor: string;
  status: ReviewStatus;
  opened_at: string;
  due_at: string;
  escalated_at: string | null;
  evidence: string;
  reason: string; // the comparison agent's, or "" when it gave none that could be shown
  judged: boolean; // false when no judgment came back from the agent
  notes: { at: string; by: string; text: string }[];
  outcome: { at: string; by: string; reason: string } | null;
  claims: ReviewClaim[];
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
  limit_reached: boolean; // the day's limit on model use
};
export type Worked = { claim: { case_id: string; holder: string; answered: boolean } | null };

// The results view (app/results.py): each number is measured in this demo, read from the log, or an assumption.
export type Timed = { case_id: string; seconds: number; open_seconds: number | null; still_waiting: boolean };
export type Correction = {
  case_id: string;
  at: string;
  adjuster: string;
  payment: PaymentKind;
  action: 'changed the amount' | 'sent back';
  recommended_amount: number | null;
  amount: number | null;
  reason: string;
};
export type ImageTest = {
  date: string;
  model: string;
  claims: number;
  runs: number;
  readings: number;
  matched: number;
  unsure: number;
  misses: { claim_id: string; planted: string; read: string; run: number }[];
};
export type Assumption =
  | 'claims'
  | 'adjuster_productive_minutes_per_day'
  | 'days_to_decide'
  | 'desk_adjusters'
  | 'today_faster_percent'
  | 'production_model_cents_per_claim';
export type Results = {
  timed: Timed[];
  timed_minutes: number | null; // the average over timed claims with nothing left to decide
  cost: { claims: number; total_usd: number; per_claim_usd: number | null };
  corrections: Correction[];
  image_test: ImageTest;
  assumptions: {
    steps: { step: string; low: number; mid: number; high: number; basis: string }[]; // today's path
    claimsurge_steps: { step: string; minutes: number; basis: string }[];
    inputs: Record<Assumption, number> & { basis: Record<Assumption, string> };
  };
};

// Who you're acting as in this tab, sent with each request. The app applies its access rules to that person.
let person = '';
export const actAs = (roleId: string) => {
  person = roleId;
};

/** The app said no. The message is its sentence saying why. */
export class Refused extends Error {}

// Told after each request that can change the demo or be what a tour step waits for, so the tour checks its steps.
const requestListeners = new Set<() => void>();
export function afterRequest(listener: () => void) {
  requestListeners.add(listener);
  return () => void requestListeners.delete(listener);
}
// Not the tour's own reads, nor the ones that only ask whether the agents are still working.
const noteRequest = (path: string) => {
  if (!/^(tour|roles)\b|\/progress|\/working/.test(path)) requestListeners.forEach((listener) => listener());
};

export async function call(path: string, init?: RequestInit) {
  const headers = new Headers(init?.headers);
  headers.set('x-claimsurge-person', person);
  const response = await fetch(`/api/${path}`, { ...init, headers });
  noteModelLimit(response);
  noteRequest(path);
  if (response.status === 403) throw new Refused((await response.json()).detail);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response;
}

// The guided tour (app/tour.py): each step's state from what the app has recorded.
export type TourStep = {
  done: boolean;
  roles: string[]; // the roles that can do what's next
  hint: string | null; // what to do first, when it can't be done yet
  point: string | null; // what the screen rings (app/tour.py), or null for nothing
  limit_note?: boolean; // step 12's line for the daily limit applies
};
export type TourStatus = {
  working: boolean; // the agents are working on a claim
  agents: 'ready' | 'stopped' | 'off'; // stopped at the day's limit on model use, or not connected
  unassigned: string | null; // a claim the desk adjuster can't open, for step 11
  steps: TourStep[];
};

export const getTour = async (): Promise<TourStatus> => (await call('tour')).json();

export const getRoles = async (): Promise<Role[]> => (await call('roles')).json();

export const getPolicies = async (): Promise<Policy[]> => (await call('claims-system/policies')).json();

export const getClaims = async (): Promise<Claim[]> => (await call('claims-system/claims')).json();

export const getStorm = async (): Promise<Storm> => (await call('storm')).json();

export const getResults = async (): Promise<Results> => (await call('results')).json();

export const loadStorm = async (): Promise<Storm> => (await call('storm', { method: 'POST' })).json();

export const getCases = async (): Promise<CaseLine[]> => (await call('cases')).json();

/** The SIU investigator's reviews, or what the supervisor is told of them. */
export const getReviews = async (): Promise<Review[]> => (await call('reviews')).json();
export const getReviewNotices = async (): Promise<ReviewNotice[]> => (await call('reviews')).json();

/** A change to a review, with the app's sentence when it says no. */
async function changeReview(path: string, body: object) {
  const response = await fetch(`/api/reviews/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'x-claimsurge-person': person },
    body: JSON.stringify(body),
  });
  noteRequest(`reviews/${path}`);
  if (response.ok) return;
  const why = (await response.json().catch(() => null))?.detail;
  throw new Refused(typeof why === 'string' ? why : 'That couldn’t be saved. Try again.');
}

export const addReviewNote = (reviewId: string, text: string) =>
  changeReview(`${encodeURIComponent(reviewId)}/notes`, { text });

export const closeReview = (reviewId: string, outcome: 'cleared' | 'confirmed', reason: string) =>
  changeReview(`${encodeURIComponent(reviewId)}/outcome`, { outcome, reason });

export const getCase = async (caseId: string): Promise<Case> =>
  (await call(`cases/${encodeURIComponent(caseId)}`)).json();

/** Puts the work the same agents did before the demo on the claim, unless it has work of its own by now. */
export const openPrepared = async (caseId: string) => {
  await call(`cases/${encodeURIComponent(caseId)}/prepared`, { method: 'POST' });
};

/** The agents' new steps on an open claim. It isn't logged as another open of it. */
export const getProgress = async (caseId: string, after: number): Promise<Progress> =>
  (await call(`cases/${encodeURIComponent(caseId)}/progress?after=${after}`)).json();

/** Approves together the advances the adjuster was shown and kept. Only the header can say who is approving. */
export async function approveBatch(advances: { case_id: string; amount: number }[]) {
  const response = await fetch('/api/batch-approvals', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'x-claimsurge-person': person },
    body: JSON.stringify({ advances }),
  });
  noteRequest('batch-approvals');
  if (response.ok) return;
  const why = (await response.json().catch(() => null))?.detail;
  throw new Refused(typeof why === 'string' ? why : 'The batch couldn’t be approved. Check the list and try again.');
}

/** The adjuster's decision on one payment. Only the header can say who is deciding. */
export async function decide(
  caseId: string,
  decision: { kind: PaymentKind; action: 'approve' | 'change' | 'send_back'; amount: number | null; reason: string },
) {
  const response = await fetch(`/api/cases/${encodeURIComponent(caseId)}/decisions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-claimsurge-person': person,
      'x-claimsurge-seconds': String(secondsOn(caseId)), // time on the claim so far, for the results view
    },
    body: JSON.stringify(decision),
  });
  noteRequest(`cases/${caseId}/decisions`);
  if (response.ok) return;
  const why = (await response.json().catch(() => null))?.detail;
  throw new Refused(typeof why === 'string' ? why : 'The decision couldn’t be saved. Try again.');
}

/** Asks the assistant about the open claim, or has it get something. Returns the claim as it then stands. */
export async function ask(caseId: string, question: string): Promise<{ case: Case; changed: boolean }> {
  const response = await fetch(`/api/cases/${encodeURIComponent(caseId)}/questions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'x-claimsurge-person': person },
    body: JSON.stringify({ question }),
  });
  noteModelLimit(response); // so the box says when the agents have stopped for today
  noteRequest(`cases/${caseId}/questions`);
  if (response.ok) return response.json();
  // A sentence saying why, with nothing to try again, unless the assistant just gave no answer.
  const why = (await response.json().catch(() => null))?.detail;
  if (response.status !== 502 && typeof why === 'string') throw new Refused(why);
  throw new Error(`questions: HTTP ${response.status}`);
}

export const resetDemo = async () => {
  await call('reset', { method: 'POST' });
};

export const getSampleAnswers = async (): Promise<SampleAnswers> => (await call('demo/sample-answers')).json();

export const workOnNextSampleAnswer = async (after: string): Promise<Worked> =>
  (await call(`demo/sample-answers?after=${encodeURIComponent(after)}`, { method: 'POST' })).json();
