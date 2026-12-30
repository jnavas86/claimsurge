import type { Case } from './api';
import { PAYMENT_WORDS } from './DecisionActions';
import { money } from './format';

export type Kind = 'Agent' | 'Rule' | 'Policyholder' | 'Adjuster' | 'SIU';
export type Entry = {
  key: string;
  time: string;
  kind: Kind;
  who: string;
  text: string;
  why?: string | null;
  decision?: boolean; // an adjuster's decision, the one row that stands out
  claimLink?: boolean; // a write to the claims system
};

const listed = (words: string[]) =>
  words.length > 1 ? `${words.slice(0, -1).join(', ')} and ${words.at(-1)}` : words.join('');

// Where the log's steps fall among what else happened in the same second (the ranks in historyOf).
const LOG_RANK = 3;

/** Everything that happened on a claim, oldest first, from what's already recorded: the case, the policyholder's
 * messages, the agents' log, the adjuster's questions and decisions, and the writes to the claims system. */
export function historyOf(found: Case): Entry[] {
  const events: { at: number; rank: number; entry: Entry }[] = [];
  const add = (rank: number, entry: Entry, at = Date.parse(entry.time)) => events.push({ at, rank, entry });
  const rules = { kind: 'Rule', who: 'Rules' } as const;

  const first = found.policy.holder.split(' ')[0];
  const told = found.messages.length ? `, and put the first message to ${first} on it` : '';
  add(0, {
    ...rules,
    key: 'opened',
    time: found.first_contact_at ?? found.opened_at,
    text: `Opened the case, because the home was in ${found.storm}’s path${told}.`,
  });

  const labels = new Map(found.photos.map((photo) => [photo.name, photo.label]));
  found.messages
    .filter((message) => message.from === 'policyholder')
    .forEach((reply, index) => {
      // A message stored by an earlier build doesn't list its photos, so the first one counts them all.
      const sent = (reply.photos ?? (index ? [] : [...labels.keys()])).map((name) => `“${labels.get(name)}”`);
      const photos = sent.length
        ? `Sent ${sent.length} ${sent.length === 1 ? 'photo' : 'photos'}: ${listed(sent)}.`
        : 'Sent no photos.';
      let text = photos;
      if (index === 0 && found.answer) {
        const home = found.answer.livable ? 'can' : 'can’t';
        text = found.answer.damaged
          ? `Confirmed the home is damaged and ${home} be lived in. ${photos}`
          : 'Reported no damage, so the case is closed.';
        if (found.answer.simulated) text += ' Simulated answer, played by the demo control.';
      } else if (reply.note || reply.no_photo) {
        text = [
          sent.length ? photos : '',
          reply.note ? `Added a note: “${reply.note}”` : '',
          reply.no_photo ? 'Said there is no photo that shows why the home can’t be lived in.' : '',
        ]
          .filter(Boolean)
          .join(' ');
      }
      add(1, { key: `reply-${index}`, time: reply.at, kind: 'Policyholder', who: found.policy.holder, text });
    });

  if (found.filed_at) {
    // Filing is part of the policyholder's confirmation, so it follows it even when both fall in the same second.
    add(
      2,
      { ...rules, key: 'filed', time: found.filed_at, text: 'Filed the claim in the claims system.', claimLink: true },
      Math.max(Date.parse(found.filed_at), Date.parse(found.answer?.at ?? found.filed_at)),
    );
  }

  // The investigator's outcome, just before the rule that acts on it.
  const review = found.siu_review;
  if (review?.outcome) {
    const { at, by, finding } = review.outcome;
    const text = finding ? `Confirmed the finding: “${finding}”` : 'Cleared the SIU review.';
    add(2, { key: 'siu-outcome', time: at, kind: 'SIU', who: by, text });
  }

  const questions = new Map(found.steps.flatMap((step) => (step.question ? [[step.run, step.question] as const] : [])));
  const logged: { at: number; entry: Entry }[] = [];
  found.steps.forEach((step, index) => {
    const at = Date.parse(step.run_started) + step.after_s * 1000;
    const time = new Date(at).toISOString();
    const question = questions.get(step.run);
    if (question) {
      questions.delete(step.run); // once, just before the first step that answering it took
      const text = `Asked the assistant: “${question.text}”`;
      logged.push({ at, entry: { key: `question-${step.run}`, time, kind: 'Adjuster', who: question.by, text } });
    }
    const rule = step.who === 'Rules';
    const started = step.decided_by === 'rule' && !rule ? ' Started by a rule.' : '';
    logged.push({
      at,
      entry: {
        key: `step-${index}`,
        time,
        kind: rule ? 'Rule' : 'Agent',
        who: step.who,
        text: step.question?.reply ?? `${step.what}${started}`,
        why: step.why,
      },
    });
  });

  for (const decision of found.decisions) {
    const { id, outcome, amount, recommended_amount, reason, decided_at, payment_requested_at } = decision;
    const what = PAYMENT_WORDS[decision.kind];
    const changed = outcome === 'approved' && recommended_amount !== null && amount !== recommended_amount;
    const did =
      outcome === 'sent back'
        ? `Sent back the ${what}`
        : changed
          ? `Changed the ${what} from ${money(recommended_amount)} to ${money(amount)} and approved it`
          : `Approved the ${what}, ${money(amount)}`;
    add(4, {
      key: `decision-${id}`,
      time: decided_at,
      kind: 'Adjuster',
      who: decision.decided_by,
      text: reason ? `${did}: “${reason}”` : `${did}.`,
      decision: true,
    });

    // A payment request that failed at first and was sent again later gets a row of its own.
    const later = payment_requested_at && Date.parse(payment_requested_at) - Date.parse(decided_at) > 60_000;
    let payment = '';
    if (outcome === 'approved') {
      if (!amount) payment = ' There was nothing to pay.';
      else if (!payment_requested_at) payment = ' The payment isn’t requested yet.';
      else if (!later) payment = ` Requested the ${money(amount)} payment.`;
    }
    add(5, {
      ...rules,
      key: `write-${id}`,
      time: decided_at,
      text: `Wrote the decision to the claims system.${payment}`,
      claimLink: true,
    });
    if (later) {
      const text = `Requested the ${money(amount)} payment in the claims system.`;
      add(5, { ...rules, key: `payment-${id}`, time: payment_requested_at, text, claimLink: true });
    }
  }

  // The log is already in the order things happened, so the rest is merged into it and it's never re-sorted. Times
  // are kept to the second: within one, the policyholder's answer and the filing come first, and decisions last.
  events.sort((a, b) => a.at - b.at || a.rank - b.rank);
  const history: Entry[] = [];
  let next = 0;
  for (const { at, entry } of logged) {
    while (next < events.length && (events[next].at - at || events[next].rank - LOG_RANK) < 0) {
      history.push(events[next++].entry);
    }
    history.push(entry);
  }
  return [...history, ...events.slice(next).map((event) => event.entry)];
}
