import { makeStyles, shorthands } from '@fluentui/react-components';
import { useEffect, useRef, type RefObject } from 'react';
import type { TourStep } from './api';
import { color } from './theme';

// The space kept clear inside the ring, around what's pointed at.
const PAD = 8;

const useStyles = makeStyles({
  // The thing stays as it is, inside an ink ring; the rest of the page is slightly dimmed. The dim is the ring's
  // outline, so nothing is covered for a pointer, and it has no shadow and no motion.
  ring: {
    position: 'fixed',
    zIndex: 9, // over the page, under the tour's panel
    boxSizing: 'border-box',
    pointerEvents: 'none',
    ...shorthands.border('3px', 'solid', color.ink),
    outlineStyle: 'solid',
    outlineWidth: '200vmax', // wide enough to reach the far corner of the screen, rounded as it is
    outlineColor: 'rgba(17, 17, 20, 0.05)', // any darker, and gray text on a soft panel drops below 4.5 to 1
  },
});

// One place a step can point at. The first one on the page being shown wins.
export type Spot = {
  at: string; // a CSS selector
  claims?: string[]; // only on these claims' own pages
  role?: string; // only while acting as this
  awayFrom?: string[]; // the way back, on any page but the list and these claims'
};

// The sample story's claims (app/tour.py).
const MARISOL = 'CS-2026-00417';
const LUCIA = 'CS-2026-00440';
const NORA = 'CS-2026-00444';
const DIEGO = 'CS-2026-00446';
const ABARA = 'CS-2026-00448';

const at = (selector: string): Spot => ({ at: selector });
const row = (claim: string) => at(`main a[href="#${claim}"]`);
const on = (claim: string | string[], selector: string): Spot => ({ at: selector, claims: [claim].flat() });
const back = (...claims: string[]): Spot => ({ at: 'main a[href="#"]', awayFrom: claims });

// The policyholder's links into their home, not the ones that call a person; the first answer's form, not the later
// one for photos; and what says the claim is filed.
const PHONE = [
  at('section[aria-labelledby="next-steps"]'),
  at('main form:not([aria-labelledby="photos-needed"] *)'),
  at('main ol[aria-label="Messages"] a[href^="#"]'),
];
const ASK = 'section[aria-labelledby="ask-title"]';
const DECIDE = '#record-decision';
const LUCIAS = { role: 'policyholder-lucia' };
const CONTROL = [at('section[aria-label="Demo control"] button'), at('section[aria-label="Demo control"]')];

// Steps 3 and 4 follow Marisol's claim, or the one prepared earlier that stands in for it.
const opening = (claim: string) => [row(claim), on(claim, DECIDE), back(claim)];
const deciding = (claim: string) => [
  on(claim, `${DECIDE} [role="status"] p`), // once approved: the sentence with "Open the claims system"
  on(claim, `${DECIDE} [data-tour="actions"]`),
  on(claim, DECIDE),
  row(claim),
  back(claim),
];

// What each step points at, as docs/design/tour-script.md says.
const STEPS: Spot[][] = [
  [], // the opening
  [at('section[aria-label="Load the storm"] button'), at('section[aria-label="Cases opened"]')],
  PHONE,
  opening(MARISOL),
  deciding(MARISOL),
  PHONE,
  [row(LUCIA), on(LUCIA, '#record-log'), back(LUCIA)],
  [
    { ...at('section[aria-labelledby="photos-needed"]'), ...LUCIAS },
    { ...at('main ol[aria-label="Messages"] li:last-child a[href^="#"]'), ...LUCIAS },
    row(LUCIA),
    on(LUCIA, DECIDE),
    back(LUCIA),
  ],
  [at(ASK), row(LUCIA), back()],
  [...CONTROL, at('section[aria-label="Ready for your decision"]'), back()],
  [at('section[aria-labelledby="batch-title"]'), back()],
  [], // step 11: the refusal, below
  [row(DIEGO), on(DIEGO, DECIDE), at('section[aria-labelledby^="finding-"]'), back(DIEGO)],
  [row(NORA), on(NORA, '#record-checklist [data-tour="suspicious"]'), on(NORA, '#record-checklist'), back(NORA)],
  [at('section[aria-labelledby="minutes-title"]'), at('header a[href="#results"]')],
];

/** Where step `number` points, given what the app says to ring. `unassigned` is the claim step 11 is refused. */
export function spotsFor(number: number, step: TourStep, unassigned: string | null): Spot[] {
  const { point } = step;
  if (!point) return [];
  if (point === 'demo-control') return CONTROL;
  if (point === 'ask') return [on(LUCIA, ASK), row(LUCIA), back(LUCIA)];
  if (point === 'stand-in') return number === 4 ? deciding(ABARA) : opening(ABARA);
  if (point.startsWith('prepared:')) {
    return [at(`button[aria-label="Open ${point.slice('prepared:'.length)}’s prepared claim"]`), back()];
  }
  if (number === 11) return unassigned ? [on(unassigned, 'main [role="alert"]')] : [];
  return STEPS[number] ?? [];
}

function find(spots: Spot[], role: string): Element | null {
  const page = window.location.hash.slice(1);
  for (const spot of spots) {
    if (spot.role && spot.role !== role) continue;
    if (spot.claims && !spot.claims.includes(page)) continue;
    if (spot.awayFrom && (!page || spot.awayFrom.includes(page))) continue;
    const found = document.querySelector(spot.at);
    if (found) return found;
  }
  return null;
}

/** Scrolls the thing into the part of the screen that's free, in the middle when it fits. No motion. */
function bringIntoView(target: Element, room: number) {
  const box = target.getBoundingClientRect();
  if (box.top >= PAD && box.bottom <= room - PAD) return;
  const fits = box.height + 2 * PAD <= room;
  window.scrollBy({ top: fits ? box.top - (room - box.height) / 2 : box.top - PAD });
}

/** A ring around what the step points at, under the sheet on a phone. It follows the page, hides while the thing is
 * out of sight, and lets every click through. */
export function Pointer({ spots, role, sheet }: { spots: Spot[]; role: string; sheet: RefObject<HTMLElement | null> | null }) {
  const styles = useStyles();
  const ring = useRef<HTMLDivElement>(null);
  const wanted = JSON.stringify(spots);

  useEffect(() => {
    const list = JSON.parse(wanted) as Spot[];
    let frame = 0;
    let shown: Element | undefined;
    let corner = '';
    // Each frame, so the ring follows scrolling, resizing and what arrives on screen, such as the agents' steps.
    const follow = () => {
      frame = requestAnimationFrame(follow);
      const marker = ring.current!;
      const target = find(list, role);
      if (!target) {
        marker.hidden = true;
        return;
      }
      const room = window.innerHeight - (sheet?.current?.offsetHeight ?? 0);
      if (target !== shown) {
        shown = target;
        const radius = parseFloat(getComputedStyle(target).borderTopLeftRadius) || 0;
        corner = `${radius ? radius + PAD : 16}px`;
        bringIntoView(target, room); // once for each thing, so it never fights the viewer's own scrolling
      }
      const box = target.getBoundingClientRect();
      marker.hidden = box.bottom <= 0 || box.top >= room || box.width === 0;
      Object.assign(marker.style, {
        top: `${box.top - PAD}px`,
        left: `${box.left - PAD}px`,
        width: `${box.width + 2 * PAD}px`,
        height: `${box.height + 2 * PAD}px`,
        borderRadius: corner,
      });
    };
    follow();
    return () => cancelAnimationFrame(frame);
  }, [wanted, role, sheet]);

  return <div ref={ring} className={styles.ring} data-tour-ring="page" aria-hidden="true" hidden />;
}
