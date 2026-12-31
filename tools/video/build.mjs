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
import { cutAppFootage } from './cut.mjs';
const here = dirname(fileURLToPath(import.meta.url));
const home = process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge');
const work = join(home, 'work');
const modules = join(here, 'node_modules');
const script = JSON.parse(readFileSync(join(here, 'script.json'), 'utf8'));
const edit = JSON.parse(readFileSync(join(here, 'edit.json'), 'utf8'));

rmSync(join(work, 'compositions'), { recursive: true, force: true });
mkdirSync(join(work, 'assets', 'fonts'), { recursive: true });
mkdirSync(join(work, 'assets', 'media'), { recursive: true });
for (const name of ['index.html', 'hyperframes.json', 'meta.json', 'compositions'])
  cpSync(join(here, name), join(work, name), { recursive: true });
cpSync(join(here, 'app-scene.js'), join(work, 'assets', 'app-scene.js'));
cpSync(join(modules, 'gsap', 'dist', 'gsap.min.js'), join(work, 'assets', 'gsap.min.js'));
cpSync(join(modules, '@fontsource-variable', 'dm-sans', 'files', 'dm-sans-latin-opsz-normal.woff2'), join(work, 'assets', 'fonts', 'dm-sans.woff2'));
for (const clip of ['ian-beat1.mp4', 'ian-beat11.mp4']) {
  const from = join(home, 'footage', clip);
  if (!existsSync(from)) throw new Error(`Missing ${from}: run node footage.mjs first`);
  cpSync(from, join(work, 'assets', 'media', clip));
}
cutAppFootage(edit, join(home, 'footage'), join(work, 'assets', 'media'));
writeFileSync(join(work, 'compositions', 'captions.html'), captions());
console.log(`Built in ${work}`);

const args = process.argv.slice(2);
if (args.length) {
  const cli = join(modules, 'hyperframes', 'bin', 'hyperframes.mjs');
  const env = { ...process.env, HYPERFRAMES_NO_TELEMETRY: '1', DO_NOT_TRACK: '1' };
  process.exit(spawnSync(process.execPath, [cli, ...args], { cwd: work, env, stdio: 'inherit' }).status ?? 1);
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
      // Beat 6 keeps its captions beside the phone.
      const aside = beat.captionCenter ? ` style="left: ${2 * beat.captionCenter - 1920}px"` : '';
      return `    <div id="${id}" class="clip cap${dark}" data-start="${(beat.start + caption.at).toFixed(2)}" data-duration="${duration.toFixed(2)}" data-track-index="0"${aside}><span class="pill">${escape(caption.text)}</span></div>`;
    }),
  );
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
