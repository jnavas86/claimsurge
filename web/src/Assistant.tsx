import {
  Button,
  createCustomFocusIndicatorStyle,
  Input,
  makeStyles,
  mergeClasses,
  shorthands,
  Skeleton,
  SkeletonItem,
} from '@fluentui/react-components';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ask, Refused, type Case, type Part, type Turn } from './api';
import { useButtonStyles } from './buttons';
import { moment } from './format';
import { WorkingDot } from './labels';
import { stoppedForToday } from './LimitNotice';
import { useModelLimit } from './modelLimit';
import { Mark } from './marks';
import { usePageStyles } from './pageStyles';
import { SourceLink, sourceOf, type Target } from './sources';
import { color } from './theme';

const useStyles = makeStyles({
  // design.md's one card for the whole assistant.
  card: {
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
    padding: '24px',
    backgroundColor: color.white,
    ...shorthands.border('1px', 'solid', color.outline),
    ...shorthands.borderRadius('20px'),
  },
  header: { display: 'flex', flexDirection: 'column', gap: '8px' },
  name: { display: 'flex', alignItems: 'center', gap: '12px' },
  about: { fontSize: '13px', color: color.gray, textWrap: 'pretty' },
  starters: { display: 'flex', flexWrap: 'wrap', gap: '8px' },
  // Until there's a question the conversation is empty, and takes no room in the card.
  log: { ':empty': { marginTop: '-16px' } },
  thread: { listStyleType: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: '16px' },
  turn: { display: 'flex', flexDirection: 'column', gap: '16px', scrollMarginTop: '24px', scrollMarginBottom: '24px' },
  // design.md's messages: hers in black at the right, the assistant's in soft gray at the left.
  asked: {
    alignSelf: 'flex-end',
    maxWidth: '85%',
    padding: '12px 16px',
    backgroundColor: color.ink,
    color: color.white,
    fontSize: '14px',
    lineHeight: '1.5',
    overflowWrap: 'anywhere',
    ...shorthands.borderRadius('20px', '20px', '4px', '20px'),
  },
  answer: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px', maxWidth: '92%' },
  fact: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '6px' },
  bubble: {
    display: 'flex',
    flexDirection: 'column',
    gap: '8px',
    padding: '12px 16px',
    backgroundColor: color.soft,
    fontSize: '14px',
    overflowWrap: 'anywhere',
    ...shorthands.borderRadius('20px', '20px', '20px', '4px'),
  },
  // The source link sits under the facts it supports, in line with their words.
  source: { display: 'flex', paddingLeft: '16px' },
  when: { fontSize: '13px', color: color.gray },
  // design.md's outline button, for a starter question and for an action the assistant offers.
  outline: {
    minHeight: '44px',
    backgroundColor: color.white,
    textAlign: 'left',
    ...shorthands.borderStyle('solid'),
    ...shorthands.borderWidth('1px'),
    ...shorthands.borderColor(color.outline),
    ':hover': { backgroundColor: color.soft, ...shorthands.borderColor(color.outline) },
  },
  starter: { paddingLeft: '16px', paddingRight: '16px', fontSize: '13px' },
  offer: { paddingLeft: '18px', paddingRight: '18px', fontSize: '14px' },
  working: { display: 'flex', alignItems: 'center', gap: '10px', fontSize: '13px', color: color.gray },
  // At the day's limit, the box gives way to why: design.md's status, a dot and words.
  stopped: { display: 'flex', alignItems: 'baseline', gap: '10px', fontSize: '14px' },
  dot: { flexShrink: 0, width: '10px', height: '10px', backgroundColor: color.amber, ...shorthands.borderRadius('999px') },
  problem: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '12px' },
  // The question box: an outlined pill with the field and a round black button.
  box: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    padding: '5px 5px 5px 20px',
    backgroundColor: color.white,
    ...shorthands.border('1px', 'solid', color.outline),
    ...shorthands.borderRadius('999px'),
    ':focus-within': { outlineStyle: 'solid', outlineWidth: '2px', outlineColor: color.ink, outlineOffset: '2px' },
  },
  label: { position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clipPath: 'inset(50%)', whiteSpace: 'nowrap' },
  field: {
    flexGrow: 1,
    minWidth: 0,
    minHeight: '44px',
    paddingLeft: 0,
    paddingRight: 0,
    backgroundColor: 'transparent',
    ...shorthands.borderStyle('none'),
    '::after': { display: 'none' },
    '& input': { paddingLeft: 0, paddingRight: 0, fontSize: '14px' },
    '& input::placeholder': { color: color.gray, opacity: 1 },
  },
  send: {
    flexShrink: 0,
    width: '44px',
    height: '44px',
    minWidth: '44px',
    padding: 0,
    backgroundColor: color.ink,
    color: color.white,
    ...shorthands.borderStyle('none'),
    ...shorthands.borderRadius('999px'),
    ':hover': { backgroundColor: color.ink, color: color.white, opacity: 0.88 },
    ':hover:active': { backgroundColor: color.ink, color: color.white },
    ...createCustomFocusIndicatorStyle({
      ...shorthands.borderRadius('999px'),
      outlineStyle: 'solid',
      outlineWidth: '2px',
      outlineColor: color.ink,
      outlineOffset: '2px',
      boxShadow: 'none',
    }),
  },
  loading: { display: 'flex', flexDirection: 'column', gap: '16px' },
  heading: { width: '220px', maxWidth: '100%', height: '32px', ...shorthands.borderRadius('16px') },
  pill: { height: '56px', ...shorthands.borderRadius('999px') },
});

/** Questions to start with, each only when it fits where the claim stands. */
function startersFor(found: Case): string[] {
  const amount = found.group !== 'unchecked' && found.payments.some((payment) => payment.amount !== null);
  const decided = found.status === 'closed' || found.group === 'decided';
  const list = found.checklist;
  const missing =
    !decided && (!list || !!list.why_no_advance || list.conditions.some((c) => c.status !== 'established'));
  return [
    ...(amount ? ['Why this amount?'] : []),
    ...(missing ? ['What is still missing?'] : []),
    ...(found.askable && !decided ? [`Ask ${found.policy.holder.split(' ')[0]} for a photo`] : []),
  ];
}

/** The assistant's card: the question box and conversation, about the open claim only. The assistant answers from the
 * claim's records, with each fact's source, and has the agents get what she asks. It can't decide anything. */
export function Assistant({
  found,
  onShow,
  onAnswer,
}: {
  found: Case;
  onShow: (to: Target) => void;
  onAnswer: (next: Case, changed: boolean) => void;
}) {
  const styles = useStyles();
  const page = usePageStyles();
  const button = useButtonStyles();
  const limit = useModelLimit();
  const [question, setQuestion] = useState('');
  const [pending, setPending] = useState('');
  const [failed, setFailed] = useState<{ question: string; why: string; again: boolean }>();
  const shown = useRef(found.conversation.length);
  const newest = useRef<HTMLLIElement>(null);
  const waiting = useRef<HTMLLIElement>(null);
  const here = useRef(true);

  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);

  // A new question or answer comes into view, only as far as it needs to.
  useEffect(() => {
    if (pending) waiting.current?.scrollIntoView({ block: 'nearest' });
    else if (found.conversation.length > shown.current) newest.current?.scrollIntoView({ block: 'nearest' });
    shown.current = found.conversation.length;
  }, [pending, found.conversation.length]);

  async function send(text: string) {
    const asked = text.trim();
    if (!asked || pending) return;
    setFailed(undefined);
    setPending(asked);
    if (text === question) setQuestion(''); // a starter or an offer leaves what she was typing
    try {
      const answer = await ask(found.case_id, asked);
      if (here.current) onAnswer(answer.case, answer.changed); // not after she has moved to another claim
    } catch (error) {
      setFailed(
        error instanceof Refused
          ? { question: asked, why: error.message, again: false }
          : { question: asked, why: 'The assistant gave no answer.', again: true },
      );
    }
    setPending('');
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    send(question);
  }

  const turns = found.conversation;
  const starters = limit ? [] : startersFor(found);
  return (
    <section className={styles.card} aria-labelledby="ask-title">
      <div className={styles.header}>
        <div className={styles.name}>
          <Mark actor="agent" size={32} />
          <h2 id="ask-title" className={page.section}>
            Ask the assistant
          </h2>
        </div>
        <p className={styles.about}>
          It answers from this claim’s records and can ask the agents to get more. It can’t approve, deny or pay.
        </p>
      </div>
      {starters.length > 0 && (
        <div className={styles.starters}>
          {starters.map((starter) => (
            <Button
              key={starter}
              className={mergeClasses(button.pill, styles.outline, styles.starter)}
              disabledFocusable={!!pending}
              onClick={() => send(starter)}
            >
              {starter}
            </Button>
          ))}
        </div>
      )}
      {/* Always there, so a screen reader hears what appears in it. */}
      <div role="log" aria-label="Conversation" className={styles.log}>
        {(turns.length > 0 || pending || failed) && (
          <ol className={styles.thread}>
            {turns.map((turn, index) => (
              <li key={turn.id} className={styles.turn} ref={index === turns.length - 1 ? newest : undefined}>
                <p className={styles.asked}>{turn.question}</p>
                <Reply turn={turn} found={found} onShow={onShow} />
                {turn.offer && index === turns.length - 1 && !pending && !limit && (
                  <div>
                    <Button
                      className={mergeClasses(button.pill, styles.outline, styles.offer)}
                      onClick={() => send(turn.offer!)}
                    >
                      {turn.offer}
                    </Button>
                  </div>
                )}
              </li>
            ))}
            {(pending || failed) && (
              <li className={styles.turn} ref={waiting}>
                <p className={styles.asked}>{pending || failed!.question}</p>
                {pending ? (
                  <p className={styles.working}>
                    <WorkingDot />
                    Reading the claim…
                  </p>
                ) : limit ? null : ( // at the day's limit, the message below says why
                  <div className={styles.problem}>
                    <p>{failed!.why}</p>
                    {failed!.again && (
                      <Button className={mergeClasses(button.pill, button.secondary)} onClick={() => send(failed!.question)}>
                        Ask again
                      </Button>
                    )}
                  </div>
                )}
              </li>
            )}
          </ol>
        )}
      </div>
      {limit ? (
        <p className={styles.stopped}>
          <span className={styles.dot} aria-hidden="true" />
          <span>
            {stoppedForToday(limit)} To reach {found.policy.holder.split(' ')[0]}, call {found.policy.phone}, the number on
            the claim.
          </span>
        </p>
      ) : (
        <form className={styles.box} onSubmit={submit}>
          <label htmlFor="ask" className={styles.label}>
            Ask a question or give an instruction
          </label>
          <Input
            id="ask"
            className={styles.field}
            appearance="filled-lighter"
            placeholder="Ask, or say what to get"
            maxLength={500}
            autoComplete="off"
            value={question}
            onChange={(_, data) => setQuestion(data.value)}
          />
          <Button type="submit" aria-label="Send" className={styles.send} disabledFocusable={!!pending}>
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              <path
                d="M8 13V3M3.5 7.5L8 3l4.5 4.5"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </Button>
        </form>
      )}
    </section>
  );
}

/** One answer, then anything that has come back since for what it asked the policyholder. */
function Reply({ turn, found, onShow }: { turn: Turn; found: Case; onShow: (to: Target) => void }) {
  const styles = useStyles();
  return (
    <>
      <Facts parts={turn.parts} found={found} onShow={onShow} />
      {turn.reports.map((report) => (
        <div key={report.at} className={styles.answer}>
          <span className={styles.when}>Back since you asked, {moment(report.at)}</span>
          <Facts parts={report.parts} found={found} onShow={onShow} />
        </div>
      ))}
    </>
  );
}

/** Facts from the same source share a bubble, with their source link under it. */
function Facts({ parts, found, onShow }: { parts: Part[]; found: Case; onShow: (to: Target) => void }) {
  const styles = useStyles();
  const groups: { source: string | null; texts: string[] }[] = [];
  for (const { source, text } of parts) {
    const last = groups[groups.length - 1];
    if (last?.source === source) last.texts.push(text);
    else groups.push({ source, texts: [text] });
  }
  return (
    <div className={styles.answer}>
      {groups.map((group, index) => (
        <div key={index} className={styles.fact}>
          <div className={styles.bubble}>
            {group.texts.map((text, line) => (
              <p key={line}>{text}</p>
            ))}
          </div>
          {group.source && (
            <span className={styles.source}>
              <SourceLink source={sourceOf(group.source, found)} onShow={onShow} />
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

export function AssistantLoading() {
  const styles = useStyles();
  return (
    <Skeleton aria-hidden="true" className={mergeClasses(styles.card, styles.loading)}>
      <SkeletonItem className={styles.heading} />
      <SkeletonItem className={styles.pill} />
    </Skeleton>
  );
}
