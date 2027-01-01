// Puts the video together outside the repository, in %USERPROFILE%\Videos\ClaimSurge\work
// (or CLAIMSURGE_VIDEO_DIR), and then runs any HyperFrames command there:
//   node build.mjs                      build only
//   node build.mjs check                build, then check the scenes
//   node build.mjs snapshot --at 5,30   build, then take stills
//   node build.mjs render -o ..\renders\intro.mp4
// Run node footage.mjs and node voice.mjs first. The voice sets the timing: {{beat-3.start}} and the like in the
// HTML are filled from it, and the scenes read window.__timing to reveal things on the words.
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { cutAppFootage } from './cut.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const home = process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge');
const work = join(home, 'work');
const modules = join(here, 'node_modules');
const read = (file) => JSON.parse(readFileSync(file, 'utf8'));
const script = read(join(here, 'script.json'));
const voice = join(home, 'audio', script.voice.replace(/[^\w-]+/g, '_'));
for (const file of ['narration.wav', 'timing.json'])
  if (!existsSync(join(voice, file))) throw new Error(`Missing ${join(voice, file)}: run node voice.mjs first`);
const timing = read(join(voice, 'timing.json'));

rmSync(join(work, 'compositions'), { recursive: true, force: true });
mkdirSync(join(work, 'assets', 'fonts'), { recursive: true });
mkdirSync(join(work, 'assets', 'media'), { recursive: true });
for (const name of ['hyperframes.json', 'meta.json']) cpSync(join(here, name), join(work, name));
cpSync(join(here, 'app-scene.js'), join(work, 'assets', 'app-scene.js'));
cpSync(join(modules, 'gsap', 'dist', 'gsap.min.js'), join(work, 'assets', 'gsap.min.js'));
cpSync(join(modules, '@fontsource-variable', 'dm-sans', 'files', 'dm-sans-latin-opsz-normal.woff2'), join(work, 'assets', 'fonts', 'dm-sans.woff2'));
for (const clip of ['ian-beat1.mp4', 'ian-beat11.mp4']) {
  const from = join(home, 'footage', clip);
  if (!existsSync(from)) throw new Error(`Missing ${from}: run node footage.mjs first`);
  cpSync(from, join(work, 'assets', 'media', clip));
}
cpSync(join(voice, 'narration.wav'), join(work, 'assets', 'media', 'narration.wav'));
writeFileSync(join(work, 'assets', 'media', 'timing.js'), `window.__timing = ${JSON.stringify(timing)};
// Beat("beat-3")(1, 0.5): half a second after the beat's second caption starts. .end is the beat's length.
window.Beat = (id) => {
  const beat = window.__timing.beats[id];
  const at = (i, shift = 0) => beat.captions[i].at + shift;
  at.end = beat.duration;
  return at;
};
`);
cutAppFootage(read(join(here, 'edit.json')), timing, join(home, 'footage'), join(work, 'assets', 'media'));

// The tool cards (beat 9) come in as the last sentence of that beat starts.
const beat9 = timing.beats['beat-9'];
const toolsAt = beat9.captions.at(-1).at - 0.4;
const values = {
  total: timing.total,
  'tools.start': (beat9.start + toolsAt).toFixed(3),
  'tools.duration': (beat9.duration - toolsAt).toFixed(3),
  // From Marisol's phone to the tool cards: the stretch that shows the app.
  'app.duration': (beat9.start + toolsAt - timing.beats['beat-6'].start).toFixed(3),
};
for (const [id, beat] of Object.entries(timing.beats)) Object.assign(values, { [`${id}.start`]: beat.start, [`${id}.duration`]: beat.duration });
const fill = (html, file) => html.replace(/\{\{([\w.-]+)\}\}/g, (_, key) => {
  if (!(key in values)) throw new Error(`${file}: unknown value {{${key}}}`);
  return values[key];
});
writeFileSync(join(work, 'index.html'), fill(readFileSync(join(here, 'index.html'), 'utf8'), 'index.html'));
mkdirSync(join(work, 'compositions'), { recursive: true });
for (const name of readdirSync(join(here, 'compositions')))
  writeFileSync(join(work, 'compositions', name), fill(readFileSync(join(here, 'compositions', name), 'utf8'), name));
writeFileSync(join(work, 'compositions', 'captions.html'), captions());
console.log(`Built in ${work}: ${timing.total} s`);

const args = process.argv.slice(2);
if (args.length) {
  const cli = join(modules, 'hyperframes', 'bin', 'hyperframes.mjs');
  const env = { ...process.env, HYPERFRAMES_NO_TELEMETRY: '1', DO_NOT_TRACK: '1' };
  process.exit(spawnSync(process.execPath, [cli, ...args], { cwd: work, env, stdio: 'inherit' }).status ?? 1);
}

// One pill per caption, at the bottom, matching the narration word for word and timed to the voice.
function captions() {
  const escape = (text) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/'/g, '’');
  const all = script.beats.flatMap((beat) =>
    beat.captions.map((text, i) => ({ beat, text, ...timing.beats[beat.id].captions[i], name: `${beat.id}-${i + 1}` })));
  const starts = all.map(({ beat, at }) => timing.beats[beat.id].start + at);
  const pills = all.map(({ beat, text, length, name }, i) => {
    // Until a moment after the voice stops, never into the next caption, and not past its scene unless still spoken.
    const end = timing.beats[beat.id].start + timing.beats[beat.id].duration;
    const next = starts[i + 1] ?? end;
    const duration = Math.min(next - starts[i] - 0.05, length + 0.8, Math.max(end - starts[i], length + 0.1));
    const dark = beat.dark ? ' dark' : '';
    // Beat 6 keeps its captions beside the phone.
    const aside = beat.captionCenter ? ` style="left: ${2 * beat.captionCenter - 1920}px"` : '';
    return `    <div id="cap-${name}" class="clip cap${dark}" data-start="${starts[i].toFixed(2)}" data-duration="${duration.toFixed(2)}" data-track-index="0"${aside}><span class="pill">${escape(text)}</span></div>`;
  });
  return `<template>
  <style>
    #root { position: absolute; inset: 0; pointer-events: none; }
    .cap { position: absolute; left: 0; right: 0; bottom: 108px; display: flex; justify-content: center; }
    .pill { max-width: 1600px; padding: 17px 36px; border: 1px solid transparent; border-radius: 999px; background: #111114; color: #ffffff; font-size: 30px; font-weight: 500; line-height: 1.3; text-align: center; }
    .cap.dark .pill { border-color: rgba(255, 255, 255, 0.22); }
  </style>
  <div id="root" data-composition-id="captions" data-width="1920" data-height="1080">
${pills.join('\n')}
  </div>
  <script>
    window.__timelines["captions"] = gsap.timeline({ paused: true });
  </script>
</template>
`;
}
