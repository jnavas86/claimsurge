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
} from '@fluentui/react-components';
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import type { Picture } from './api';
import { useButtonStyles } from './buttons';
import { day, messageTime } from './format';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { getMyCase, sendAnswer, type Message, type MyCase, type NewAnswer } from './policyholderApi';
import { ScreenError } from './states';
import { color } from './theme';
import { useAddressHash } from './useAddressHash';
import { useLoad } from './useLoad';

const WHEN: Record<Picture['name'], string> = { aerial_before: 'Before the storm', aerial_after: 'After the storm' };

const useStyles = makeStyles({
  column: { gap: '32px' },
  heading: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px' },
  gray: { color: color.gray },
  numbers: { fontSize: '13px', color: color.gray },
  thread: { listStyleType: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: '24px' },
  item: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '8px' },
  ownItem: { alignItems: 'flex-end' },
  when: { fontSize: '13px', color: color.gray },
  // The design's messages: the assistant's in soft gray at the left, yours in black at the right.
  bubble: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-start',
    gap: '10px',
    maxWidth: '300px',
    padding: '14px 16px',
    fontSize: '14px',
    ...shorthands.borderRadius('20px'),
  },
  theirs: { backgroundColor: color.soft },
  own: { backgroundColor: color.ink, color: color.white },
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
  lines: { width: 'min(260px, 100%)', height: '23px', marginBottom: '24px', ...shorthands.borderRadius('999px') },
  block: { width: 'min(300px, 100%)', height: '220px', ...shorthands.borderRadius('20px') },
});

/** The policyholder's phone: the messages, and the home the message links to. */
export function PolicyholderScreen() {
  const styles = useStyles();
  const page = usePageStyles();
  const { data, failed, retry, setData } = useLoad(getMyCase);
  const address = useAddressHash();
  const mine = data?.case;

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [address]);

  return (
    <main className={mergeClasses(page.page, page.phone)} aria-busy={!data && !failed}>
      <div className={mergeClasses(page.main, styles.column)}>
        {mine && address === mine.case_id ? (
          <YourHome mine={mine} onAnswered={(answered) => setData({ case: answered })} />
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
              <Thread mine={mine} />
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
  return (
    <ol className={styles.thread} aria-label="Messages">
      {mine.messages.map((message, index) => (
        <Bubble key={index} message={message}>
          {message.link && (
            <a href={`#${message.link}`} className={styles.offer}>
              {mine.answer ? 'See your case' : 'Check on your home'}
            </a>
          )}
          {message.from === 'policyholder' && <SentPhotos mine={mine} />}
        </Bubble>
      ))}
    </ol>
  );
}

function Bubble({ message, children }: { message: Message; children?: ReactNode }) {
  const styles = useStyles();
  const own = message.from === 'policyholder';
  return (
    <li className={mergeClasses(styles.item, own && styles.ownItem)}>
      <span className={styles.when}>
        {own ? 'You' : 'AI assistant'}, {messageTime(message.at)}
      </span>
      <div className={mergeClasses(styles.bubble, own ? styles.own : styles.theirs)}>
        {message.paragraphs.map((paragraph) => (
          <p key={paragraph}>{paragraph}</p>
        ))}
        <Reach message={message} className={styles.callInMessage} />
      </div>
      {children}
    </li>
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

function SentPhotos({ mine }: { mine: MyCase }) {
  const styles = useStyles();
  const sent = mine.sample_photos.filter((photo) => mine.answer?.photos.some(({ name }) => name === photo.name));
  if (!sent.length) return null;
  return (
    <div className={styles.sent}>
      <div className={styles.thumbnails}>
        {sent.map((photo) => (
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

function YourHome({ mine, onAnswered }: { mine: MyCase; onAnswered: (mine: MyCase) => void }) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const [justSent, setJustSent] = useState(false);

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
      {mine.answer && <NextSteps mine={mine} focus={justSent} />}
      <Pictures mine={mine} />
      {!mine.answer && (
        <AnswerForm
          mine={mine}
          onAnswered={(answered) => {
            setJustSent(true);
            onAnswered(answered);
            window.scrollTo(0, 0);
          }}
        />
      )}
    </>
  );
}

/** What happens next, once the policyholder has answered. */
function NextSteps({ mine, focus }: { mine: MyCase; focus: boolean }) {
  const styles = useStyles();
  const title = useRef<HTMLHeadingElement>(null);
  const damaged = mine.answer?.damaged;

  // After sending, reading starts at the answer's result.
  useEffect(() => {
    if (focus) title.current?.focus({ preventScroll: true });
  }, [focus]);

  return (
    <section className={styles.panel} aria-labelledby="next-steps">
      <h2 id="next-steps" ref={title} tabIndex={-1} className={styles.panelTitle}>
        {damaged ? 'Your claim is filed' : 'Your case is closed'}
      </h2>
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
      <Reach message={mine.messages[0]} />
    </section>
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
            <fieldset className={styles.fieldset}>
              <legend className={mergeClasses(styles.legend, styles.question)}>Add photos, if you can</legend>
              <div className={styles.pictures}>
                {mine.sample_photos.map((photo) => (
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
                        setPicked((names) =>
                          data.checked ? [...names, photo.name] : names.filter((name) => name !== photo.name),
                        )
                      }
                    />
                  </div>
                ))}
              </div>
              <p className={styles.madeUp}>Sample photos, made up and AI-generated, as if from your phone.</p>
            </fieldset>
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
