import { makeStyles, mergeClasses, shorthands, type GriffelStyle } from '@fluentui/react-components';
import { useEffect, useRef, type RefObject } from 'react';
import type { TourStep } from './api';
import { color } from './theme';

// The highlight, from docs/design/design.md, in px: a gap around what's pointed at, the blue ring, and a pale ring of
// the same blue. The dim starts outside the pale ring, so what's pointed at and both rings stay at full brightness.
const GAP = 4;
const LINE = 3;
const HALO = 8;
const pale = (strength: number) => `rgba(59, 91, 253, ${strength})`; // color.blue
const DIM = 'rgba(17, 17, 20, 0.35)';

/** The two rings, the same on the page and in the tour's panel. */
export const RINGS: GriffelStyle = {
  ...shorthands.border(`${LINE}px`, 'solid', color.blue),
  outlineStyle: 'solid',
  outlineWidth: `${HALO}px`,
  outlineColor: pale(0.2),
};

const useStyles = makeStyles({
  // Over the page and under the tour's panel, which is never dimmed. Every click goes through.
  layer: { position: 'fixed', zIndex: 9, boxSizing: 'border-box', pointerEvents: 'none' },
  // The dim is an outline around a hole, so nothing covers what's pointed at.
  dim: {
    outlineStyle: 'solid',
    outlineWidth: '200vmax', // wide enough to reach the far corner of the screen, rounded as it is
    outlineColor: DIM,
  },
  all: { top: 0, right: 0, bottom: 0, left: 0, backgroundColor: DIM },
  ring: RINGS,
});

/** The whole page dimmed, while the ring is on a button or link in the tour's panel. Every click goes through. */
export function Dim() {
  const styles = useStyles();
  return <div className={mergeClasses(styles.layer, styles.all)} data-tour-dim="" aria-hidden="true" />;
}

/** One gentle pulse of the pale ring, unless the viewer asked for less motion. */
export function pulse(ring: Element) {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const rest = { outlineWidth: `${HALO}px`, outlineColor: pale(0.2) };
  ring.animate([rest, { outlineWidth: `${2 * HALO}px`, outlineColor: pale(0.4) }, rest], {
    duration: 900,
    easing: 'ease-in-out',
  });
}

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
// The assistant's request for photos, on Lucia's phone.
const HER_REQUEST = { ...at('section[aria-labelledby="photos-needed"]'), ...LUCIAS };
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
  // Step 5: once the agents ask for photos, the request takes the place of "Your claim is filed".
  [PHONE[0], HER_REQUEST, ...PHONE.slice(1)],
  [row(LUCIA), on(LUCIA, '#record-log'), back(LUCIA)],
  [
    HER_REQUEST,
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
  const clear = GAP + LINE + HALO + 1; // so both rings are in sight too
  if (box.top >= clear && box.bottom <= room - clear) return;
  const fits = box.height + 2 * clear <= room;
  window.scrollBy({ top: fits ? box.top - (room - box.height) / 2 : box.top - clear });
}

/** Puts a layer `out` px around the box. */
function place(layer: HTMLElement, box: DOMRect, out: number, radius: number, hidden: boolean) {
  layer.hidden = hidden;
  Object.assign(layer.style, {
    top: `${box.top - out}px`,
    left: `${box.left - out}px`,
    width: `${box.width + 2 * out}px`,
    height: `${box.height + 2 * out}px`,
    borderRadius: `${radius}px`,
  });
}

/** Highlights what the step points at, under the sheet on a phone. It follows the page, hides while the thing is out
 * of sight, pulses once when it moves to something new, and lets every click through. */
export function Pointer({ spots, role, sheet }: { spots: Spot[]; role: string; sheet: RefObject<HTMLElement | null> | null }) {
  const styles = useStyles();
  const dim = useRef<HTMLDivElement>(null);
  const ring = useRef<HTMLDivElement>(null);
  const wanted = JSON.stringify(spots);

  useEffect(() => {
    const list = JSON.parse(wanted) as Spot[];
    let frame = 0;
    let shown: Element | undefined;
    let radius = 0;
    let moved = false;
    // Each frame, so the ring follows scrolling, resizing and what arrives on screen, such as the agents' steps.
    const follow = () => {
      frame = requestAnimationFrame(follow);
      const target = find(list, role);
      if (!target) {
        dim.current!.hidden = ring.current!.hidden = true;
        return;
      }
      const room = window.innerHeight - (sheet?.current?.offsetHeight ?? 0);
      if (target !== shown) {
        shown = target;
        moved = true;
        const corner = parseFloat(getComputedStyle(target).borderTopLeftRadius) || 0;
        radius = corner ? corner + GAP + LINE : 16; // the ring follows the thing's corners
        bringIntoView(target, room); // once for each thing, so it never fights the viewer's own scrolling
      }
      const box = target.getBoundingClientRect();
      const out = box.bottom <= 0 || box.top >= room || box.width === 0;
      place(dim.current!, box, GAP + LINE + HALO, radius + HALO, out);
      place(ring.current!, box, GAP + LINE, radius, out);
      if (moved && !out) {
        moved = false;
        pulse(ring.current!);
      }
    };
    follow();
    return () => cancelAnimationFrame(frame);
  }, [wanted, role, sheet]);

  return (
    <>
      <div ref={dim} className={mergeClasses(styles.layer, styles.dim)} data-tour-dim="" aria-hidden="true" hidden />
      <div ref={ring} className={mergeClasses(styles.layer, styles.ring)} data-tour-ring="page" aria-hidden="true" hidden />
    </>
  );
}
