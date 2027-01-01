// Cuts the app recordings as edit.json says (one video per beat and screen), ending each piece on the word it belongs
// to, and writes the pointer's path, the clicks and each piece's timing to assets/media/edit.js, for the scenes to draw.
// Used by build.mjs.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const FPS = 30;

export function cutAppFootage(edit, timing, footage, media) {
  const recordings = {};
  for (const take of ['app', 'assistant']) {
    const listed = join(footage, take, 'clips.json');
    if (!existsSync(listed)) throw new Error(`Missing ${listed}: run node record.mjs, then node footage.mjs`);
    for (const clip of JSON.parse(readFileSync(listed, 'utf8'))) recordings[clip.name] = clip;
  }
  const overlays = {};
  for (const [track, pieces] of Object.entries(edit.tracks)) {
    const beat = timing.beats[track.replace(/-(phone|desk)$/, '')];
    const cue = (until) => {
      const [, base, caption, shift] = /^(c(\d+)|end)([+-][\d.]+)?$/.exec(until);
      return (base === 'end' ? beat.duration : beat.captions[Number(caption)].at) + Number(shift ?? 0);
    };
    const inputs = [];
    const chains = [];
    const pointer = [];
    const clicks = [];
    const timed = [];
    let start = 0;
    pieces.forEach(([name, from, to, until], i) => {
      const file = join(footage, 'app-mp4', `${name}.mp4`);
      if (!existsSync(file)) throw new Error(`Missing ${file}: run node footage.mjs`);
      const frames = Math.round(cue(until) * FPS) - Math.round(start * FPS);
      if (frames < 3) throw new Error(`${track} piece ${i + 1} would last ${frames} frames: check its "until" (${until})`);
      const seconds = frames / FPS;
      if (to > from && (to - from) / seconds > 5) console.log(`  ${track} piece ${i + 1} plays ${((to - from) / seconds).toFixed(1)}x fast`);
      inputs.push('-ss', String(from), '-i', file);
      const speed = to > from
        ? `trim=duration=${(to - from).toFixed(3)},setpts=(PTS-STARTPTS)*${(seconds / (to - from)).toFixed(6)},fps=${FPS}`
        : 'trim=end_frame=1,setpts=PTS-STARTPTS';
      chains.push(`[${i}:v]${speed},tpad=stop_mode=clone:stop_duration=${Math.ceil(seconds) + 1},fps=${FPS},trim=end_frame=${frames},setpts=PTS-STARTPTS[v${i}]`);
      timed.push({ from, to, start: Number(start.toFixed(3)), seconds: Number(seconds.toFixed(3)) });

      const events = recordings[name].events;
      const last = events.filter((e) => e.type === 'pointer' && e.t <= from).at(-1);
      if (last) pointer.push([start, last.x, last.y]);
      for (const e of events.filter((e) => e.t > from && e.t <= to)) {
        const t = start + ((e.t - from) * seconds) / (to - from);
        if (e.type === 'pointer') pointer.push([t, e.x, e.y]);
        if (e.type === 'click') clicks.push([t, e.x, e.y]);
      }
      start += seconds;
    });
    const round = ([t, x, y]) => [Number(t.toFixed(3)), Math.round(x), Math.round(y)];
    overlays[track] = { pointer: pointer.map(round), clicks: clicks.map(round), pieces: timed };

    const output = join(media, `${track}.mp4`);
    const signature = JSON.stringify([pieces, timed, ...pieces.map(([name]) => statSync(join(footage, 'app-mp4', `${name}.mp4`)).mtimeMs)]);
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
