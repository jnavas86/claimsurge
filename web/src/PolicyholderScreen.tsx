import {
  Button,
  Checkbox,
  createCustomFocusIndicatorStyle,
  Field,
  makeStyles,
  mergeClasses,
  Radio,
  RadioGroup,
  shorthands,
  Skeleton,
  SkeletonItem,
  Textarea,
} from '@fluentui/react-components';
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import type { Picture } from './api';
import { Bubble } from './Bubble';
import { useButtonStyles } from './buttons';
import { day } from './format';
import { WorkingDot } from './labels';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import {
  addToClaim,
  getMyCase,
  getWorking,
  sendAnswer,
  type Message,
  type MyCase,
  type NewAnswer,
  type SamplePhoto,
} from './policyholderApi';
import { ScreenError } from './states';
import { color } from './theme';
import { useAddressHash } from './useAddressHash';
import { useLoad } from './useLoad';

const WHEN: Record<Picture['name'], string> = { aerial_before: 'Before the storm', aerial_after: 'After the storm' };
// While the agents work, the phone checks for their message this often.
const CHECK_EVERY_MS = 5000;

const useStyles = makeStyles({
  column: { gap: '32px' },
  heading: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px' },
  gray: { color: color.gray },
  numbers: { fontSize: '13px', color: color.gray },
  thread: { listStyleType: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: '24px' },
  // The call link stays 44px tall to tap, without adding space around its one line of text.
  callInMessage: { marginTop: '-8px', marginBottom: '-10px' },
  // The design's outline button, for the action the assistant offers.
  offer: {
    display: 'inline-flex',
    alignItems: 'center',
    minHeight: '44px',
    padding: '0 20px',
    backgroundColor: color.white,
    color: color.ink,
    fontSize: '13px',
    fontWeight: 500,
    textDecorationLine: 'none',
    ...shorthands.border('1px', 'solid', color.outline),
    ...shorthands.borderRadius('999px'),
    ':hover': { backgroundColor: color.soft },
    ...createCustomFocusIndicatorStyle({
      outlineStyle: 'solid',
      outlineWidth: '2px',
      outlineColor: color.ink,
      outlineOffset: '2px',
      ...shorthands.borderRadius('999px'),
    }),
  },
  sent: { display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '6px' },
  thumbnails: { display: 'flex', flexWrap: 'wrap', justifyContent: 'flex-end', gap: '8px' },
  thumbnail: {
    width: '96px',
    height: '96px',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('16px'),
  },
  section: { display: 'flex', flexDirection: 'column', gap: '16px' },
  pictures: { display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', columnGap: '16px', rowGap: '12px' },
  figure: { margin: 0, display: 'flex', flexDirection: 'column', gap: '8px' },
  picture: {
    display: 'block',
    width: '100%',
    height: 'auto',
    aspectRatio: '1',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('16px'),
  },
  caption: { fontSize: '13px', lineHeight: '1.45', color: color.gray },
  captionTitle: { display: 'block', fontWeight: 500, color: color.ink },
  madeUp: { fontSize: '12px', color: color.gray },
  panel: {
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
    padding: '32px',
    backgroundColor: color.soft,
    ...shorthands.borderRadius('20px'),
  },
  panelTitle: { fontSize: '22px', fontWeight: 500, letterSpacing: '-0.01em', lineHeight: '1.25' },
  steps: { margin: 0, paddingLeft: '20px', display: 'flex', flexDirection: 'column', gap: '8px' },
  form: { display: 'flex', flexDirection: 'column', gap: '32px' },
  question: { fontSize: '16px', fontWeight: 500 },
  // A choice not picked yet stays ink: in gray, as Fluent draws it, it looks switched off.
  choice: {
    minHeight: '44px',
    alignItems: 'center',
    '& .fui-Radio__input:enabled:not(:checked) ~ .fui-Radio__label': { color: color.ink },
    '& .fui-Checkbox__input:enabled:not(:checked) ~ .fui-Checkbox__label': { color: color.ink },
  },
  fieldset: { margin: 0, padding: 0, minWidth: 0, ...shorthands.borderStyle('none') },
  legend: { padding: 0, marginBottom: '12px' },
  submit: { alignSelf: 'stretch' },
  requestForm: { display: 'flex', flexDirection: 'column', gap: '16px' },
  // A long button's words wrap on a narrow phone.
  wrap: { height: 'auto', paddingTop: '10px', paddingBottom: '10px', whiteSpace: 'normal', lineHeight: '1.35' },
  // The note field, with no border around it: white on the soft panel, soft on the page. The focus ring is the
  // design's, in ink.
  note: {
    ...shorthands.borderStyle('none'),
    ...shorthands.borderRadius('16px'),
    '::after': { display: 'none' },
    ':focus-within': { outlineStyle: 'solid', outlineWidth: '2px', outlineColor: color.ink, outlineOffset: '2px' },
  },
  noteOnPanel: { backgroundColor: color.white },
  noteOnPage: { backgroundColor: color.soft },
  // The design's "agent is working" line: a pulsing dot and what is happening.
  working: { display: 'flex', alignItems: 'center', gap: '10px', fontSize: '13px', color: color.gray },
  lines: { width: 'min(260px, 100%)', height: '23px', marginBottom: '24px', ...shorthands.borderRadius('999px') },
  block: { width: 'min(300px, 100%)', height: '220px', ...shorthands.borderRadius('20px') },
});

/** The policyholder's phone: the messages, and the home the message links to. */
export function PolicyholderScreen() {
  const styles = useStyles();
  const page = usePageStyles();
  const [checks, setChecks] = useState(0);
  const { data, failed, retry, setData } = useLoad(getMyCase, '', checks);
  const address = useAddressHash();
  const mine = data?.case;
  const working = mine?.working;

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [address]);

  // While the agents work, the phone waits for them to finish, then reads what they left.
  useEffect(() => {
    if (!working) return;
    const timer = window.setInterval(async () => {
      if (!(await getWorking().catch(() => true))) setChecks((count) => count + 1);
    }, CHECK_EVERY_MS);
    return () => window.clearInterval(timer);
  }, [working]);

  // What the app replied to a send is newer than any check still on its way, so a new check replaces that one.
  function show(latest: MyCase) {
    setData({ case: latest });
    setChecks((count) => count + 1);
  }

  return (
    <main className={mergeClasses(page.page, page.phone)} aria-busy={!data && !failed}>
      <div className={mergeClasses(page.main, styles.column)}>
        {mine && address === mine.case_id ? (
          <YourHome mine={mine} onSent={show} />
        ) : (
          <>
            <div className={styles.heading}>
              <h1 className={page.title}>Your claim</h1>
              {mine && <p className={styles.gray}>Messages about your home at {mine.address}.</p>}
            </div>
            {failed ? (
              <ScreenError message="Your messages couldn’t be read." onRetry={retry} />
            ) : !data ? (
              <Skeleton aria-label="Loading">
                <SkeletonItem className={styles.lines} />
                <SkeletonItem className={styles.block} />
              </Skeleton>
            ) : mine ? (
              <>
                <Thread mine={mine} />
                {mine.working && <Working>The AI assistant is checking your claim…</Working>}
              </>
            ) : (
              <p className={page.empty}>Messages about your claim will appear here after a storm reaches your home.</p>
            )}
          </>
        )}
      </div>
    </main>
  );
}

function Thread({ mine }: { mine: MyCase }) {
  const styles = useStyles();
  // The one request still waiting for photos, if there is one.
  const waiting = mine.request ? mine.messages.map((message) => !!message.asks_for).lastIndexOf(true) : -1;
  const asked = mine.request?.for_photos ? 'Send photos' : 'Reply';
  return (
    <ol className={styles.thread} aria-label="Messages">
      {mine.messages.map((message, index) => (
        <Bubble
          key={index}
          message={message}
          from={message.from === 'policyholder' ? 'You' : 'AI assistant'}
          footer={<Reach message={message} className={styles.callInMessage} />}
        >
          {message.link && (
            <a href={`#${message.link}`} className={styles.offer}>
              {index === waiting ? asked : mine.answer ? 'See your case' : 'Check on your home'}
            </a>
          )}
          {message.from === 'policyholder' && <SentPhotos photos={message.photos ?? []} />}
        </Bubble>
      ))}
    </ol>
  );
}

function Working({ children }: { children: ReactNode }) {
  const styles = useStyles();
  return (
    <p className={styles.working} role="status">
      <WorkingDot />
      {children}
    </p>
  );
}

/** A link that calls a person, on the messages that offer one. */
function Reach({ message, className }: { message: Message; className?: string }) {
  const link = useLinkStyles();
  if (!message.phone) return null;
  return (
    <a href={`tel:+1${message.phone.replace(/\D/g, '')}`} className={mergeClasses(link.source, className)}>
      {message.reach}
    </a>
  );
}

function SentPhotos({ photos }: { photos: SamplePhoto[] }) {
  const styles = useStyles();
  if (!photos.length) return null;
  return (
    <div className={styles.sent}>
      <div className={styles.thumbnails}>
        {photos.map((photo) => (
          <img
            key={photo.name}
            className={styles.thumbnail}
            src={`${photo.url}&width=344`}
            width={96}
            height={96}
            alt={`${photo.label}. AI-generated.`}
          />
        ))}
      </div>
      <span className={styles.madeUp}>AI-generated sample photos.</span>
    </div>
  );
}

type Sent = '' | 'answer' | 'photos' | 'note' | 'no_photo';

const THANKS: Record<Exclude<Sent, '' | 'answer'>, string> = {
  photos: 'Thanks, your photos are in.',
  note: 'Thanks, your note is on your claim.',
  no_photo: 'Thanks for telling us. An adjuster will look at your claim and may call you.',
};

function YourHome({ mine, onSent }: { mine: MyCase; onSent: (mine: MyCase) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const [justSent, setJustSent] = useState<Sent>('');

  function sent(what: Sent, latest: MyCase) {
    setJustSent(what);
    onSent(latest);
    // With something still asked for, the form stays where it is and says what arrived.
    if (!latest.request) window.scrollTo(0, 0);
  }

  return (
    <>
      <div className={styles.heading}>
        <a href="#" className={link.source}>
          ← Messages
        </a>
        <h1 className={page.title}>Your home</h1>
        <p className={styles.gray}>
          {mine.address}, {mine.town}, Florida
        </p>
        <span className={styles.numbers}>
          Case {mine.case_id} · Policy {mine.policy_id}
        </span>
      </div>
      {mine.request ? null : mine.answer && <NextSteps mine={mine} justSent={justSent} />}
      {/* One form, kept where it is, so what's half written stays when a request arrives. */}
      {mine.add && <SendMore mine={mine} onSent={sent} />}
      <Pictures mine={mine} />
      {!mine.answer && <AnswerForm mine={mine} onAnswered={(answered) => sent('answer', answered)} />}
    </>
  );
}

/** What happens next, once the policyholder has answered. */
function NextSteps({ mine, justSent }: { mine: MyCase; justSent: Sent }) {
  const styles = useStyles();
  const title = useRef<HTMLHeadingElement>(null);
  const damaged = mine.answer?.damaged;

  // After sending, reading starts at the result.
  useEffect(() => {
    if (justSent) title.current?.focus({ preventScroll: true });
  }, [justSent]);

  return (
    <section className={styles.panel} aria-labelledby="next-steps">
      <h2 id="next-steps" ref={title} tabIndex={-1} className={styles.panelTitle}>
        {damaged ? 'Your claim is filed' : 'Your case is closed'}
      </h2>
      {justSent && justSent !== 'answer' && <p>{THANKS[justSent]}</p>}
      {damaged ? (
        <>
          <p>Claim {mine.case_id} is with your insurer. What happens next:</p>
          <ol className={styles.steps}>
            <li>Your claim is checked against your policy, with your photos and the pictures of your home.</li>
            <li>An adjuster, a person, reviews it and decides.</li>
            <li>If something is missing, you’ll get a message here.</li>
          </ol>
        </>
      ) : (
        <p>You reported no damage, so no claim was filed. If you find damage later, call us.</p>
      )}
      {mine.working && <Working>Checking your claim…</Working>}
      <Reach message={mine.messages[0]} />
    </section>
  );
}

/** What the policyholder can send on a filed claim: what the assistant asked for, or a photo or a note at any time. */
function SendMore({ mine, onSent }: { mine: MyCase; onSent: (what: Sent, latest: MyCase) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const button = useButtonStyles();
  const [picked, setPicked] = useState<string[]>([]);
  const [note, setNote] = useState('');
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState('');
  // What arrived while the same request stayed open, such as a note beside a request for photos.
  const [stillAsked, setStillAsked] = useState<{ text: string; what: Exclude<Sent, '' | 'answer'> }>();
  const status = useRef<HTMLParagraphElement>(null);
  const request = mine.request;
  const add = mine.add!;
  // A photo sent since it was picked is no longer offered.
  const chosen = picked.filter((name) => add.photos.some((photo) => photo.name === name));
  const arrived = request && stillAsked?.text === request.text ? stillAsked.what : undefined;

  useEffect(() => {
    if (stillAsked) status.current?.focus({ preventScroll: true });
  }, [stillAsked]);

  function delivered(what: Exclude<Sent, '' | 'answer'>, latest: MyCase) {
    setPicked([]);
    setNote('');
    setSending(false);
    if (latest.request) setStillAsked({ text: latest.request.text, what });
    onSent(what, latest);
  }

  async function deliver(noPhoto: boolean) {
    if (sending) return;
    const words = note.trim();
    if (!noPhoto && !chosen.length && !words) {
      return setProblem(request?.for_photos ? 'Pick a photo, then send.' : 'Write a note or pick a photo, then send.');
    }
    setSending(true);
    setProblem('');
    const what = noPhoto ? 'no_photo' : chosen.length ? 'photos' : 'note';
    try {
      return delivered(what, await addToClaim({ photos: chosen, note: words, no_photo: noPhoto }));
    } catch {
      // It may have arrived although the reply didn't.
      const latest = await getMyCase().catch(() => undefined);
      if (latest?.case && latest.case.messages.length > mine.messages.length) return delivered(what, latest.case);
    }
    setSending(false);
    setProblem('That didn’t send. Try again.');
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    deliver(false);
  }

  // A request keeps the name the guided tour points at (web/src/TourPointer.tsx).
  const heading = request ? 'photos-needed' : 'add-to-claim';

  return (
    <section className={request ? styles.panel : styles.section} aria-labelledby={heading}>
      <h2 id={heading} className={request ? styles.panelTitle : page.section}>
        {!request ? 'Add to your claim' : request.for_photos ? 'We need more photos' : 'We have a question'}
      </h2>
      {request ? (
        <p>{request.text}</p>
      ) : (
        <p className={styles.gray}>Add a photo or a short note at any time. It goes on your claim and is read like the rest.</p>
      )}
      {request && arrived && (
        <p ref={status} tabIndex={-1} role="status">
          {THANKS[arrived]}
          {request.for_photos && ' We still need the photos.'}
        </p>
      )}
      <form className={styles.requestForm} onSubmit={submit}>
        {add.photos.length ? (
          <PhotoPicker
            legend={request ? 'Choose the photos to send' : 'Choose photos to add'}
            photos={add.photos}
            picked={chosen}
            onPick={(names) => {
              setPicked(names);
              setProblem('');
            }}
          />
        ) : (
          request?.for_photos && <p>There are no more sample photos for this home.</p>
        )}
        <Field label={request ? 'Add a short note (optional)' : 'Your note'}>
          <Textarea
            appearance="filled-lighter"
            className={mergeClasses(styles.note, request ? styles.noteOnPanel : styles.noteOnPage)}
            value={note}
            maxLength={500}
            rows={3}
            onChange={(_, data) => {
              setNote(data.value);
              setProblem('');
            }}
          />
        </Field>
        {problem && <p role="alert">{problem}</p>}
        <Button
          type="submit"
          className={mergeClasses(button.pill, request ? button.primary : button.secondary, styles.submit)}
          disabledFocusable={sending}
        >
          {sending ? 'Sending…' : !request ? 'Add to my claim' : request.for_photos ? 'Send photos' : 'Send'}
        </Button>
        {add.no_photo && (
          <Button
            className={mergeClasses(button.pill, request ? button.onPanel : button.secondary, styles.submit, styles.wrap)}
            disabledFocusable={sending}
            onClick={() => deliver(true)}
          >
            I don’t have a photo of why I can’t live there
          </Button>
        )}
      </form>
      {request && <Reach message={mine.messages[0]} />}
    </section>
  );
}

/** Sample photos to pick from, two to a row, as if from the phone. */
function PhotoPicker({
  legend,
  photos,
  picked,
  onPick,
}: {
  legend: string;
  photos: SamplePhoto[];
  picked: string[];
  onPick: (names: string[]) => void;
}) {
  const styles = useStyles();
  return (
    <fieldset className={styles.fieldset}>
      <legend className={mergeClasses(styles.legend, styles.question)}>{legend}</legend>
      <div className={styles.pictures}>
        {photos.map((photo) => (
          <div key={photo.name} className={styles.figure}>
            <label htmlFor={photo.name}>
              <Photo url={photo.url} alt="" />
            </label>
            <Checkbox
              className={styles.choice}
              id={photo.name}
              label={photo.label}
              checked={picked.includes(photo.name)}
              onChange={(_, data) =>
                onPick(data.checked ? [...picked, photo.name] : picked.filter((name) => name !== photo.name))
              }
            />
          </div>
        ))}
      </div>
      <p className={styles.madeUp}>Sample photos, made up and AI-generated, as if from your phone.</p>
    </fieldset>
  );
}

function Pictures({ mine }: { mine: MyCase }) {
  const styles = useStyles();
  const page = usePageStyles();
  if (!mine.pictures.length) return null;
  return (
    <section className={styles.section}>
      <h2 className={page.section}>Pictures of your home</h2>
      <p className={styles.gray}>Your case uses pictures of your home taken from above, before and after the storm.</p>
      <div className={styles.pictures}>
        {mine.pictures.map((picture) => (
          <figure key={picture.name} className={styles.figure}>
            <Photo url={picture.url} alt={`Your home from above, ${WHEN[picture.name].toLowerCase()}. AI-generated.`} />
            <figcaption className={styles.caption}>
              <span className={styles.captionTitle}>{WHEN[picture.name]}</span>
              {day(picture.taken)}
            </figcaption>
          </figure>
        ))}
      </div>
      <p className={styles.madeUp}>All images in this demo are AI-generated.</p>
    </section>
  );
}

/** A square picture, two to a row. Each screen asks for the width it needs. */
function Photo({ url, alt }: { url: string; alt: string }) {
  const styles = useStyles();
  return (
    <img
      className={styles.picture}
      src={`${url}&width=344`}
      srcSet={`${url}&width=344 344w, ${url}&width=688 688w`}
      sizes="(max-width: 390px) calc(50vw - 32px), 163px"
      width={344}
      height={344}
      alt={alt}
    />
  );
}

function AnswerForm({ mine, onAnswered }: { mine: MyCase; onAnswered: (mine: MyCase) => void }) {
  const styles = useStyles();
  const button = useButtonStyles();
  const [damaged, setDamaged] = useState('');
  const [livable, setLivable] = useState('');
  const [picked, setPicked] = useState<string[]>([]);
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState('');

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (sending) return;
    if (damaged === 'yes' && !livable) return setProblem('Say whether you can live there, then file.');
    setSending(true);
    setProblem('');
    const answer: NewAnswer =
      damaged === 'yes'
        ? { damaged: true, livable: livable === 'yes', photos: picked }
        : { damaged: false, livable: null, photos: [] };
    try {
      return onAnswered(await sendAnswer(answer));
    } catch {
      // The answer may have arrived although the reply didn't.
      const latest = await getMyCase().catch(() => undefined);
      if (latest?.case?.answer) return onAnswered(latest.case);
    }
    setSending(false);
    setProblem('That didn’t send. Try again.');
  }

  return (
    <form className={styles.form} onSubmit={submit}>
      <Field label={{ children: 'Is your home damaged?', className: styles.question }}>
        <RadioGroup value={damaged} onChange={(_, data) => setDamaged(data.value)}>
          <Radio className={styles.choice} value="yes" label="Yes, it’s damaged" />
          <Radio className={styles.choice} value="no" label="No damage" />
        </RadioGroup>
      </Field>
      {damaged === 'yes' && (
        <>
          <Field label={{ children: 'Can you live there right now?', className: styles.question }}>
            <RadioGroup
              value={livable}
              onChange={(_, data) => {
                setLivable(data.value);
                setProblem('');
              }}
            >
              <Radio className={styles.choice} value="yes" label="Yes, I can stay there" />
              <Radio className={styles.choice} value="no" label="No, I can’t stay there" />
            </RadioGroup>
          </Field>
          {mine.sample_photos.length > 0 && (
            <PhotoPicker legend="Add photos, if you can" photos={mine.sample_photos} picked={picked} onPick={setPicked} />
          )}
        </>
      )}
      {damaged === 'no' && <p className={styles.gray}>No claim will be filed, and your case will close.</p>}
      {problem && <p role="alert">{problem}</p>}
      {damaged && (
        <Button
          type="submit"
          className={mergeClasses(button.pill, button.primary, styles.submit)}
          disabledFocusable={sending}
        >
          {sending ? 'Sending…' : damaged === 'yes' ? 'File my claim' : 'Close my case'}
        </Button>
      )}
      <Reach message={mine.messages[0]} />
    </form>
  );
}
