// Cuts the app recordings as edit.json says (one video per beat and screen) and writes the pointer's path and the
// clicks on the same clock, to assets/media/edit.js, for the scenes to draw. Used by build.mjs.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const FPS = 30;

export function cutAppFootage(edit, footage, media) {
  const listed = join(footage, 'app', 'clips.json');
  if (!existsSync(listed)) throw new Error(`Missing ${listed}: run node record.mjs, then node footage.mjs`);
  const recordings = Object.fromEntries(JSON.parse(readFileSync(listed, 'utf8')).map((c) => [c.name, c]));
  const overlays = {};
  for (const [track, pieces] of Object.entries(edit.tracks)) {
    const inputs = [];
    const chains = [];
    const pointer = [];
    const clicks = [];
    let start = 0;
    pieces.forEach(([name, from, to, seconds], i) => {
      const file = join(footage, 'app-mp4', `${name}.mp4`);
      if (!existsSync(file)) throw new Error(`Missing ${file}: run node footage.mjs`);
      const frames = Math.round(seconds * FPS);
      inputs.push('-ss', String(from), '-i', file);
      const speed = to > from
        ? `trim=duration=${(to - from).toFixed(3)},setpts=(PTS-STARTPTS)*${(seconds / (to - from)).toFixed(6)},fps=${FPS}`
        : 'trim=end_frame=1,setpts=PTS-STARTPTS';
      chains.push(`[${i}:v]${speed},tpad=stop_mode=clone:stop_duration=${seconds + 1},fps=${FPS},trim=end_frame=${frames},setpts=PTS-STARTPTS[v${i}]`);

      const events = recordings[name].events;
      const last = events.filter((e) => e.type === 'pointer' && e.t <= from).at(-1);
      if (last) pointer.push([start, last.x, last.y]);
      for (const e of events.filter((e) => e.t > from && e.t <= to)) {
        const t = start + ((e.t - from) * seconds) / (to - from);
        if (e.type === 'pointer') pointer.push([t, e.x, e.y]);
        if (e.type === 'click') clicks.push([t, e.x, e.y]);
      }
      start += frames / FPS;
    });
    const round = ([t, x, y]) => [Number(t.toFixed(3)), Math.round(x), Math.round(y)];
    overlays[track] = { pointer: pointer.map(round), clicks: clicks.map(round) };

    const output = join(media, `${track}.mp4`);
    const signature = JSON.stringify([pieces, ...pieces.map(([name]) => statSync(join(footage, 'app-mp4', `${name}.mp4`)).mtimeMs)]);
    const note = `${output}.txt`;
    if (existsSync(output) && existsSync(note) && readFileSync(note, 'utf8') === signature) continue;
    const join_ = `${pieces.map((_, i) => `[v${i}]`).join('')}concat=n=${pieces.length}:v=1:a=0[out]`;
    const run = spawnSync('ffmpeg', ['-v', 'error', '-y', ...inputs, '-filter_complex', `${chains.join(';')};${join_}`,
      '-map', '[out]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-g', String(FPS), output], { stdio: 'inherit' });
    if (run.status !== 0) throw new Error(`ffmpeg failed on ${output}`);
    writeFileSync(note, signature);
    console.log(`Cut ${track}: ${start.toFixed(2)} s`);
  }
  writeFileSync(join(media, 'edit.js'), `window.__edit = ${JSON.stringify(overlays)};\n`);
}
