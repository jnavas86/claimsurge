// What the app scenes (beats 6 to 9) share: slow push-ins, the pointer, taps, rings and soft cuts.
// Positions are in the app page's own pixels (1920×1080 on a desk, 390×844 on a phone). Times are the scene's.
window.AppScene = {
  // Each step is [time, [x, y, width], seconds to get there]: the part of the page that fills the card. With 0
  // seconds it jumps there, for a cut.
  views(tl, stage, cardWidth, steps) {
    const at = ([x, y, width]) => ({ scale: cardWidth / width, x: (-x * cardWidth) / width, y: (-y * cardWidth) / width });
    tl.set(stage, at(steps[0][1]), 0);
    for (let i = 1; i < steps.length; i++) {
      const [time, view, seconds = 1.2] = steps[i];
      if (!seconds) tl.set(stage, at(view), time);
      else tl.fromTo(stage, at(steps[i - 1][1]), { ...at(view), duration: seconds, ease: "power2.inOut", immediateRender: false }, time);
    }
  },
  // A ring that settles onto what changed, and leaves.
  ring(tl, element, from, to) {
    this.show(tl, element, [[from, to]]);
    tl.fromTo(element, { scale: 1.06 }, { scale: 1, duration: 0.45, ease: "power2.out", immediateRender: false }, from);
  },
  // The recorded pointer, shown only in the given [from, to] spans.
  pointer(tl, element, samples, spans) {
    for (const [time, x, y] of samples) tl.set(element, { x, y }, time);
    this.show(tl, element, spans);
  },
  // A ripple where the pointer clicked, or a finger's tap on a phone.
  clicks(tl, element, clicks) {
    const ripple = element.firstElementChild;
    tl.set(ripple, { opacity: 0 }, 0);
    clicks.forEach(([time, x, y], i) => {
      tl.set(element, { x, y }, Math.max(0, time - 0.3));
      tl.fromTo(ripple, { opacity: 0, scale: 1.5 }, { opacity: 1, scale: 1, duration: 0.25, immediateRender: false }, Math.max(0, time - 0.3));
      // Gone before the next tap starts.
      const next = clicks[i + 1]?.[0] ?? Infinity;
      const fade = Math.max(0.05, Math.min(0.45, next - 0.32 - (time + 0.05)));
      tl.fromTo(ripple, { opacity: 1, scale: 1 }, { opacity: 0, scale: 1.7, duration: fade, ease: "power2.out", immediateRender: false }, time + 0.05);
    });
  },
  show(tl, element, spans) {
    tl.set(element, { opacity: 0 }, 0);
    for (const [from, until] of spans) {
      const to = Math.max(until, from + 0.5); // so the fade out always follows the fade in
      tl.fromTo(element, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, from);
      tl.fromTo(element, { opacity: 1 }, { opacity: 0, duration: 0.25, immediateRender: false }, to - 0.25);
    }
  },
  // When a recording's moment `t` is on screen: piece number `i` of the track (from 0), as edit.json lists them.
  clock(track) {
    return (i, t) => {
      const p = window.__edit[track].pieces[i];
      return p.to > p.from ? p.start + ((t - p.from) * p.seconds) / (p.to - p.from) : p.start;
    };
  },
  // A short fade out and back where the footage jumps from one page to another.
  dips(tl, element, times) {
    for (const time of times) {
      tl.fromTo(element, { opacity: 1 }, { opacity: 0, duration: 0.18, immediateRender: false }, time - 0.18);
      tl.fromTo(element, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, time);
    }
  },
};
