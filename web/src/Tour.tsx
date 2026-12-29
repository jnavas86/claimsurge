import { Button, createCustomFocusIndicatorStyle, makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import {
  useEffect,
  useRef,
  useState,
  type Dispatch,
  type KeyboardEvent,
  type Ref,
  type SetStateAction,
} from 'react';
import type { Role, TourStatus } from './api';
import { useButtonStyles } from './buttons';
import { useLinkStyles } from './links';
import { useModelLimit } from './modelLimit';
import { restartDemo } from './ResetDemo';
import { color, PHONE } from './theme';
import { CLOSING, OPENING, STEPS, type Step } from './tourScript';
import { DOCKED, useMedia, useTourStatus, type TourState } from './useTour';

const PANEL = '320px';
const LAST = STEPS.length + 1; // the closing

const focusRing = createCustomFocusIndicatorStyle({
  outlineStyle: 'solid',
  outlineWidth: '2px',
  outlineColor: color.ink,
  outlineOffset: '-2px',
  ...shorthands.borderRadius('16px'),
});

const useStyles = makeStyles({
  // A side panel that the page makes room for, or a bottom sheet the page can scroll above. Neither covers anything
  // for good.
  panel: {
    position: 'fixed',
    zIndex: 10, // above the claim history's marks, below Fluent's menus
    boxSizing: 'border-box',
    display: 'flex',
    flexDirection: 'column',
    backgroundColor: color.white,
    fontSize: '14px',
    lineHeight: '1.55',
  },
  side: { top: 0, right: 0, bottom: 0, width: PANEL, borderLeft: `1px solid ${color.hairline}` },
  sheet: {
    left: 0,
    right: 0,
    bottom: 0,
    maxHeight: '55dvh',
    borderTop: `1px solid ${color.outline}`,
    borderTopLeftRadius: '20px',
    borderTopRightRadius: '20px',
  },
  header: {
    display: 'flex',
    flexShrink: 0,
    alignItems: 'center',
    gap: '8px',
    padding: '12px 12px 12px 24px',
    borderBottom: `1px solid ${color.hairline}`,
  },
  headerText: { flex: 1, minWidth: 0 },
  title: { margin: 0, fontSize: '16px', fontWeight: 500, outlineStyle: 'none' },
  small: { fontSize: '13px', color: color.gray },
  close: { width: '44px', height: '44px', padding: 0, ...shorthands.borderRadius('999px') },
  now: { margin: 0, fontSize: '14px', fontWeight: 500, lineHeight: '1.45' },
  body: { position: 'relative', overflowY: 'auto', overscrollBehavior: 'contain', padding: '0 24px 24px' },
  intro: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '16px', paddingTop: '24px' },
  cardTitle: { margin: 0, fontSize: '22px', fontWeight: 500, letterSpacing: '-0.01em', lineHeight: '1.25' },
  list: { listStyleType: 'none', margin: 0, padding: 0 },
  item: { borderBottom: `1px solid ${color.hairline}` },
  heading: { margin: 0, fontSize: '14px', fontWeight: 400 },
  row: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr) auto',
    alignItems: 'baseline',
    columnGap: '12px',
    width: '100%',
    minHeight: '48px',
    padding: '12px 0',
    ...shorthands.borderStyle('none'),
    backgroundColor: 'transparent',
    color: color.ink,
    fontFamily: 'inherit',
    fontSize: '14px',
    lineHeight: '1.45',
    textAlign: 'left',
    cursor: 'pointer',
    ':hover > span:nth-child(2)': { textDecorationLine: 'underline' },
    ...focusRing,
  },
  current: { fontSize: '16px', fontWeight: 500 },
  dot: {
    width: '10px',
    height: '10px',
    boxSizing: 'border-box',
    alignSelf: 'center',
    ...shorthands.borderRadius('999px'),
  },
  todo: shorthands.border('1px', 'solid', color.outline),
  done: { backgroundColor: color.green },
  status: { fontSize: '13px', fontWeight: 400, color: color.gray },
  step: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '12px', padding: '0 0 20px 22px' },
  note: {
    display: 'grid',
    gridTemplateColumns: '10px minmax(0, 1fr)',
    columnGap: '12px',
    alignItems: 'baseline',
    margin: 0,
  },
  amber: { backgroundColor: color.amber },
  parts: { margin: 0, display: 'flex', flexDirection: 'column', gap: '4px' },
  label: { marginTop: '8px', fontSize: '13px', color: color.gray },
  text: { margin: 0 },
  nav: { display: 'flex', flexWrap: 'wrap', gap: '8px', marginTop: '4px' },
  hidden: { position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clipPath: 'inset(50%)' },
  // On a phone the top bar's button says just "Tour".
  wide: { [PHONE]: { display: 'none' } },
  narrow: { display: 'none', [PHONE]: { display: 'inline' } },
});

/** The quiet way in, in the top bar. */
export function TourButton({ open, onClick, ref }: { open: boolean; onClick: () => void; ref: Ref<HTMLButtonElement> }) {
  const styles = useStyles();
  const button = useButtonStyles();
  return (
    <Button ref={ref} className={mergeClasses(button.pill, button.secondary)} aria-expanded={open} onClick={onClick}>
      <span className={styles.wide}>Guided tour</span>
      <span className={styles.narrow}>Tour</span>
    </Button>
  );
}

type Props = {
  state: TourState;
  setState: Dispatch<SetStateAction<TourState>>;
  roles: Role[];
  role: Role;
  screen: string; // changes with the role and the address
  onSwitch: (roleId: string) => void;
  onRestarted: () => void; // after the tour has reset the demo
  onClose: () => void;
  focusOnOpen: boolean; // opened from the top bar, so the keyboard comes here
};

/** The guided tour: a side panel on a wide screen, a bottom sheet otherwise. It only reads the app's status, switches
 * roles and resets the demo when asked, and closing it changes nothing. */
export function Tour({
  state, setState, roles, role, screen, onSwitch, onRestarted, onClose, focusOnOpen,
}: Props) {
  const styles = useStyles();
  const button = useButtonStyles();
  const docked = useMedia(DOCKED);
  const small = state.small && !docked;
  const panel = useRef<HTMLElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const rows = useRef<(HTMLButtonElement | null)[]>([]);
  const at = Math.min(Math.max(state.at, 0), LAST);
  const status = useTourStatus(`${screen} ${at}`);
  const done = status?.steps.filter((step) => step.done).length ?? 0;
  const announced = useAnnouncement(status);

  useMakesRoom(panel, docked);
  useKeepsClear(panel, docked || small, at, !!status?.steps[at - 1]?.done, screen);
  // While something is typed on the page, the sheet gets out of the keyboard's way. A tap on a choice leaves it.
  useEffect(() => {
    if (docked) return;
    const typing = (event: FocusEvent) => {
      const to = event.target as HTMLElement;
      if (to.matches('textarea, input:not([type=radio], [type=checkbox])') && !panel.current?.contains(to)) {
        setState((old) => ({ ...old, small: true }));
      }
    };
    document.addEventListener('focusin', typing);
    return () => document.removeEventListener('focusin', typing);
  }, [docked, setState]);

  useEffect(() => {
    if (focusOnOpen) title.current?.focus();
  }, [focusOnOpen]);

  // Moving to a step brings it to the top of the panel, and the keyboard with it, since the button pressed may be gone.
  const moved = useRef(false);
  useEffect(() => {
    const row = rows.current[at];
    const body = panel.current?.querySelector<HTMLElement>('[data-body]');
    if (body) body.scrollTop = row ? row.closest('li')!.offsetTop + 1 : 0; // past the line above it
    if (moved.current) (row ?? title.current)?.focus({ preventScroll: true });
    moved.current = false;
  }, [at, small]);

  function go(to: number) {
    moved.current = true;
    setState((old) => ({ ...old, at: to }));
  }

  function switchTo(roleId: string) {
    rows.current[at]?.focus({ preventScroll: true }); // the button goes once the role is right
    onSwitch(roleId);
  }

  function keys(event: KeyboardEvent) {
    if (event.key === 'Escape') onClose();
  }

  const current = at >= 1 && at < LAST ? STEPS[at - 1] : null;
  // Shrunk, the sheet is one line saying where the viewer is.
  const where = current ? `${at}. ${current.title}` : at === 0 ? OPENING.title : CLOSING.title;

  return (
    <aside
      id="tour"
      ref={panel}
      className={mergeClasses(styles.panel, docked ? styles.side : styles.sheet)}
      aria-labelledby="tour-title"
      onKeyDown={keys}
    >
      <div className={styles.header}>
        <div className={styles.headerText}>
          <h2 id="tour-title" ref={title} tabIndex={-1} className={small ? styles.hidden : styles.title}>
            Guided tour
          </h2>
          {small ? (
            <p className={styles.now}>
              {where}
              {current && status?.steps[at - 1]?.done && <span className={styles.small}> Done</span>}
            </p>
          ) : (
            <span className={styles.small}>
              {done} of {STEPS.length} done
            </span>
          )}
        </div>
        {!docked && (
          <Button
            className={mergeClasses(button.pill, button.secondary)}
            aria-expanded={!small}
            onClick={() => setState((old) => ({ ...old, small: !old.small }))}
          >
            {small ? 'Show' : 'Hide'}
          </Button>
        )}
        <Button
          appearance="transparent"
          className={mergeClasses(button.pill, styles.close)}
          aria-label="Close the tour"
          onClick={onClose}
          icon={
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <path d="M2 2l10 10M12 2L2 12" stroke={color.ink} strokeWidth="1.5" strokeLinecap="round" />
            </svg>
          }
        />
      </div>
      {/* Announced like a status, without being one, so each screen's own status stays the only one. */}
      <p className={styles.hidden} aria-live="polite" aria-atomic="true">
        {announced}
      </p>
      {small ? null : (
        <div className={styles.body} data-body="">
          {at === 0 && <Opening status={status} onStart={() => { onRestarted(); go(1); }} />}
          {current && (
            <ol className={styles.list} aria-label="Steps">
              {STEPS.map((step, index) => (
                <StepRow
                  key={step.title}
                  number={index + 1}
                  step={step}
                  state={status?.steps[index]}
                  current={index + 1 === at}
                  unassigned={status?.unassigned ?? null}
                  roles={roles}
                  role={role}
                  rowRef={(row) => (rows.current[index + 1] = row)}
                  onGo={go}
                  onSwitch={switchTo}
                />
              ))}
            </ol>
          )}
          {at === LAST && (
            <Closing
              onExplore={onClose}
              onAgain={() => { onRestarted(); go(1); }}
              onBack={() => go(LAST - 1)}
            />
          )}
        </div>
      )}
    </aside>
  );
}

function StepRow({
  number, step, state, current, unassigned, roles, role, rowRef, onGo, onSwitch,
}: {
  number: number;
  step: Step;
  state?: TourStatus['steps'][number];
  current: boolean;
  unassigned: string | null;
  roles: Role[];
  role: Role;
  rowRef: (row: HTMLButtonElement | null) => void;
  onGo: (to: number) => void;
  onSwitch: (roleId: string) => void;
}) {
  const styles = useStyles();
  const button = useButtonStyles();
  const link = useLinkStyles();
  // One button, to the role that can do what's next, when the viewer isn't in it.
  const wanted = state && !state.roles.includes(role.id) ? roles.find((each) => each.id === state.roles[0]) : undefined;

  return (
    <li className={styles.item}>
      <h3 className={styles.heading}>
        <button
          type="button"
          ref={rowRef}
          className={mergeClasses(styles.row, current && styles.current)}
          aria-current={current ? 'step' : undefined}
          onClick={() => onGo(number)}
        >
          <span className={mergeClasses(styles.dot, state?.done ? styles.done : styles.todo)} aria-hidden="true" />
          <span>
            {number}. {step.title}
          </span>
          {state?.done ? <span className={styles.status}>Done</span> : <span className={styles.hidden}>, not done</span>}
        </button>
      </h3>
      {current && (
        <div className={styles.step}>
          <span className={styles.small}>{step.role}</span>
          {wanted && (
            <Button className={mergeClasses(button.pill, button.secondary)} onClick={() => onSwitch(wanted.id)}>
              Switch to {wanted.name}, {wanted.role}
            </Button>
          )}
          {!state?.done && state?.hint && (
            <p className={styles.note}>
              <span className={mergeClasses(styles.dot, styles.amber)} aria-hidden="true" />
              <span>{state.hint}</span>
            </p>
          )}
          <dl className={styles.parts}>
            {step.parts.map((part, index) => (
              <div key={index}>
                <dt className={styles.label}>{part.label}</dt>
                <dd className={styles.text}>{part.text}</dd>
                {number === 11 && part.label === 'Do' && unassigned && role.id === 'adjuster' && (
                  <dd className={styles.text}>
                    <a href={`#${unassigned}`} className={link.source}>
                      Try a claim that isn’t yours →
                    </a>
                  </dd>
                )}
              </div>
            ))}
          </dl>
          <div className={styles.nav}>
            <Button className={mergeClasses(button.pill, button.secondary)} onClick={() => onGo(number - 1)}>
              Back
            </Button>
            <Button className={mergeClasses(button.pill, button.secondary)} onClick={() => onGo(number + 1)}>
              {number < STEPS.length ? 'Next step' : 'Finish'}
            </Button>
          </div>
        </div>
      )}
    </li>
  );
}

function Opening({ status, onStart }: { status?: TourStatus; onStart: () => void }) {
  const styles = useStyles();
  const button = useButtonStyles();
  const limit = useModelLimit();
  const [starting, setStarting] = useState(false);
  const [failed, setFailed] = useState(false);

  async function start() {
    if (starting) return;
    setStarting(true);
    setFailed(false);
    try {
      await restartDemo();
      onStart();
    } catch {
      setFailed(true);
      setStarting(false);
    }
  }

  return (
    <div className={styles.intro}>
      <h3 className={styles.cardTitle}>{OPENING.title}</h3>
      <p>{OPENING.text}</p>
      <p className={styles.small}>{OPENING.small}</p>
      {status?.agents === 'stopped' && (
        <p className={styles.note}>
          <span className={mergeClasses(styles.dot, styles.amber)} aria-hidden="true" />
          <span>
            The AI agents have stopped for today{limit && `: this demo spends at most $${limit} a day on AI models`}.
            The tour uses claims prepared earlier.
          </span>
        </p>
      )}
      <Button className={mergeClasses(button.pill, button.secondary)} onClick={start} disabledFocusable={starting}>
        {OPENING.start}
      </Button>
      {failed && <p role="alert">The reset didn’t work. Try again.</p>}
    </div>
  );
}

function Closing({ onExplore, onAgain, onBack }: { onExplore: () => void; onAgain: () => void; onBack: () => void }) {
  const styles = useStyles();
  const button = useButtonStyles();
  const [starting, setStarting] = useState(false);
  const [failed, setFailed] = useState(false);
  const other = mergeClasses(button.pill, button.secondary);

  async function again() {
    if (starting) return;
    setStarting(true);
    setFailed(false);
    try {
      await restartDemo();
      onAgain();
    } catch {
      setFailed(true);
      setStarting(false);
    }
  }

  return (
    <div className={styles.intro}>
      <h3 className={styles.cardTitle}>{CLOSING.title}</h3>
      <p>{CLOSING.text}</p>
      <p className={styles.small}>{CLOSING.small}</p>
      <div className={styles.nav}>
        <Button className={other} onClick={onExplore}>
          {CLOSING.explore}
        </Button>
        <Button className={other} onClick={again} disabledFocusable={starting}>
          {CLOSING.again}
        </Button>
        <Button className={other} onClick={onBack}>
          Back
        </Button>
      </div>
      {failed && <p role="alert">The reset didn’t work. Try again.</p>}
    </div>
  );
}

/** Says each step that has just become done, for a screen reader. */
function useAnnouncement(status?: TourStatus) {
  const before = useRef<boolean[]>(undefined);
  const [said, setSaid] = useState('');
  useEffect(() => {
    if (!status) return;
    const now = status.steps.map((step) => step.done);
    const newly = now.flatMap((done, index) => (done && before.current && !before.current[index] ? [index + 1] : []));
    before.current = now;
    if (newly.length) setSaid(newly.map((number) => `Step ${number} done.`).join(' '));
  }, [status]);
  return said;
}

/** The page narrows beside the side panel, or gets room to scroll above the sheet. The room doesn't shrink while the
 * tour is open, so the page doesn't jump under a finger. Focus and scrolling into view keep clear of the sheet. */
function useMakesRoom(panel: { current: HTMLElement | null }, docked: boolean) {
  useEffect(() => {
    const body = document.body;
    const root = document.documentElement;
    if (docked) {
      body.style.paddingRight = PANEL;
      body.style.setProperty('--page-side', '32px');
      return () => {
        body.style.paddingRight = '';
        body.style.removeProperty('--page-side');
      };
    }
    let room = 0;
    const fit = new ResizeObserver(() => {
      const height = panel.current!.offsetHeight;
      room = Math.max(room, height);
      body.style.paddingBottom = `${room}px`;
      root.style.scrollPaddingBottom = `${height}px`;
    });
    fit.observe(panel.current!);
    return () => {
      fit.disconnect();
      body.style.paddingBottom = '';
      root.style.scrollPaddingBottom = '';
    };
  }, [docked]);
}

// What each step points at on the page, the nearest first. The claim numbers are the sample story's.
const CLAIM = (number: string) => `main a[href="#CS-2026-00${number}"]`;
// The policyholder's links into their home, not the ones that call a person, and the first answer's form, not the
// later one for photos.
const PHONE_MESSAGE = ['main ol[aria-label="Messages"] a[href^="#"]',
  'main form:not([aria-labelledby="photos-needed"] *)'];
const TARGETS: string[][] = [
  [],
  ['section[aria-label="Load the storm"] button', 'section[aria-label="Cases opened"]'],
  PHONE_MESSAGE,
  [CLAIM('417'), '#record-decision'],
  ['#record-decision button', '#record-decision'],
  PHONE_MESSAGE,
  [CLAIM('440'), '#record-log'],
  ['section[aria-labelledby="photos-needed"]', 'main ol[aria-label="Messages"] li:last-child a[href^="#"]',
    CLAIM('440'), '#record-decision'],
  ['section[aria-labelledby="ask-title"]'],
  ['section[aria-label="Demo control"] button', 'section[aria-label="Demo control"]', 'main section[aria-label]'],
  ['section[aria-labelledby="batch-title"]'],
  ['main [role="alert"]'],
  [CLAIM('446'), '#record-decision', 'main h1'],
  [CLAIM('444'), '#record-checklist'],
  ['header a[href="#results"]', '#minutes-title'],
];
// Once a step is done, where its next words point, if that's somewhere else.
const AFTER: Record<number, string> = { 4: '#record-decision [role="status"] a' };

/** When the sheet is open, scrolls what the step points at out from under it: once for each thing it points at, so it
 * follows from a list to the claim it opens, and never fights the viewer's own scrolling. */
function useKeepsClear(
  panel: { current: HTMLElement | null }, nothingToAvoid: boolean, at: number, done: boolean, screen: string,
) {
  const after = done ? AFTER[at] : undefined;
  useEffect(() => {
    if (nothingToAvoid || !TARGETS[at]?.length) return;
    const wanted = after ? [after, ...TARGETS[at]] : TARGETS[at];
    let frame = 0;
    let shown: Element | undefined;
    const look = () => {
      frame ||= requestAnimationFrame(() => {
        frame = 0;
        const target = wanted.map((each) => document.querySelector(each)).find((each) => each !== null);
        if (!target || target === shown || !panel.current) return;
        shown = target;
        const box = target.getBoundingClientRect();
        const room = window.innerHeight - panel.current.offsetHeight;
        if (box.bottom > room || box.top < 0) {
          window.scrollBy({ top: box.height > room ? box.top - 8 : box.bottom - room + 8 });
        }
      });
    };
    const watch = new MutationObserver(look);
    watch.observe(document.body, { childList: true, subtree: true });
    look();
    return () => {
      watch.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [nothingToAvoid, at, after, screen]);
}
