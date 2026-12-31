// Puts the video together outside the repository, in %USERPROFILE%\Videos\ClaimSurge\work
// (or CLAIMSURGE_VIDEO_DIR), and then runs any HyperFrames command there:
//   node build.mjs                      build only
//   node build.mjs check                build, then check the scenes
//   node build.mjs snapshot --at 5,30   build, then take stills
//   node build.mjs render -o ..\renders\intro.mp4
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { feature } from 'topojson-client';

const here = dirname(fileURLToPath(import.meta.url));
const home = process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge');
const work = join(home, 'work');
const modules = join(here, 'node_modules');
const script = JSON.parse(readFileSync(join(here, 'script.json'), 'utf8'));

rmSync(join(work, 'compositions'), { recursive: true, force: true });
mkdirSync(join(work, 'assets', 'fonts'), { recursive: true });
for (const name of ['index.html', 'hyperframes.json', 'meta.json', 'compositions'])
  cpSync(join(here, name), join(work, name), { recursive: true });
cpSync(join(modules, 'gsap', 'dist', 'gsap.min.js'), join(work, 'assets', 'gsap.min.js'));
cpSync(join(modules, '@fontsource-variable', 'dm-sans', 'files', 'dm-sans-latin-opsz-normal.woff2'), join(work, 'assets', 'fonts', 'dm-sans.woff2'));
writeFileSync(join(work, 'assets', 'map.js'), `window.__map = ${JSON.stringify(mapData())};\n`);
writeFileSync(join(work, 'compositions', 'captions.html'), captions());
console.log(`Built in ${work}`);

const args = process.argv.slice(2);
if (args.length) {
  const cli = join(modules, 'hyperframes', 'bin', 'hyperframes.mjs');
  const env = { ...process.env, HYPERFRAMES_NO_TELEMETRY: '1', DO_NOT_TRACK: '1' };
  process.exit(spawnSync(process.execPath, [cli, ...args], { cwd: work, env, stdio: 'inherit' }).status ?? 1);
}

// Dots on the land around Florida (US Census Bureau shapes, via us-atlas) and the made-up storm's track.
function mapData() {
  const us = JSON.parse(readFileSync(join(modules, 'us-atlas', 'states-10m.json'), 'utf8'));
  const [lon0, lat0, scale, cx, cy] = [-83.6, 27.6, 122, 1320, 470];
  const project = ([lon, lat]) => [(lon - lon0) * Math.cos((lat0 * Math.PI) / 180) * scale + cx, (lat0 - lat) * scale + cy];
  const states = feature(us, us.objects.states).features.map((state) => {
    const polygons = state.geometry.type === 'Polygon' ? [state.geometry.coordinates] : state.geometry.coordinates;
    const rings = polygons.flat().map((ring) => ring.map(project));
    const xs = rings.flat().map(([x]) => x);
    const ys = rings.flat().map(([, y]) => y);
    return { id: state.id, rings, box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] };
  });
  const inside = ({ rings, box }, x, y) => {
    if (x < box[0] || y < box[1] || x > box[2] || y > box[3]) return false;
    let odd = false;
    for (const ring of rings)
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const [[xi, yi], [xj, yj]] = [ring[i], ring[j]];
        if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) odd = !odd;
      }
    return odd;
  };
  const florida = [];
  const other = [];
  for (let y = 6; y < 1080; y += 11)
    for (let x = 620 + (Math.round(y / 11) % 2) * 5.5; x < 1920; x += 11) {
      const state = states.find((s) => inside(s, x, y));
      if (state) (state.id === '12' ? florida : other).push([x, y]);
    }

  // From the Gulf to landfall on the southwest coast, then inland: the path of data/storm.json, continued.
  const [start, pull1, pull2, landfall, inland, beyond] = [[-85.7, 24.2], [-84.7, 25.0], [-83.3, 26.1], [-82.45, 26.95], [-81.95, 27.35], [-80.9, 28.2]].map(project);
  const bezier = (t) => [0, 1].map((k) => (1 - t) ** 3 * start[k] + 3 * (1 - t) ** 2 * t * pull1[k] + 3 * (1 - t) * t ** 2 * pull2[k] + t ** 3 * landfall[k]);
  const line = (a, b, t) => [0, 1].map((k) => a[k] + (b[k] - a[k]) * t);
  const track = [
    ...Array.from({ length: 41 }, (_, i) => bezier(i / 40)),
    ...Array.from({ length: 10 }, (_, i) => line(landfall, inland, (i + 1) / 10)),
    ...Array.from({ length: 16 }, (_, i) => line(inland, beyond, (i + 1) / 16)),
  ].map((point) => point.map((v) => Math.round(v * 10) / 10));
  return { florida, other, track, landfallIndex: 40 };
}

// One pill per caption, at the bottom, matching the narration word for word.
function captions() {
  const lengthsFile = join(home, 'audio', process.env.CLAIMSURGE_VOICE ?? 'af_heart', 'lengths.json');
  const lengths = existsSync(lengthsFile) ? JSON.parse(readFileSync(lengthsFile, 'utf8')) : {};
  const escape = (text) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/'/g, '’');
  const pills = script.beats.flatMap((beat) =>
    beat.captions.map((caption, i) => {
      const id = `cap-${beat.id}-${i + 1}`;
      const room = (beat.captions[i + 1]?.at ?? beat.duration) - caption.at - 0.15;
      const speech = lengths[`${beat.id}-${i + 1}`];
      const duration = speech ? Math.min(room, speech + 1) : room;
      const dark = caption.dark ?? beat.dark ? ' dark' : '';
      return `    <div id="${id}" class="clip cap${dark}" data-start="${(beat.start + caption.at).toFixed(2)}" data-duration="${duration.toFixed(2)}" data-track-index="0"><span class="pill">${escape(caption.text)}</span></div>`;
    }),
  );
  return `<template>
  <style>
    #root { position: absolute; inset: 0; pointer-events: none; }
    .cap { position: absolute; left: 0; right: 0; bottom: 108px; display: flex; justify-content: center; }
    .pill { max-width: 1536px; padding: 17px 36px; border-radius: 999px; background: #111114; color: #ffffff; font-size: 30px; font-weight: 500; line-height: 1.3; text-align: center; }
    .cap.dark .pill { background: #ffffff; color: #111114; }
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
