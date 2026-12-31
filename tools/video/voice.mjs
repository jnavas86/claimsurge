// Speaks script.json with a free local voice (Kokoro, via HyperFrames) and lays the narration on the video's clock.
// Usage: node voice.mjs. The voice and speed are set in script.json. Audio goes outside the repository, to
// %USERPROFILE%\Videos\ClaimSurge\audio\<voice>: narration.wav, and timing.json with each caption's start and length.
// Each beat is spoken as one paragraph, so the voice keeps its natural rise and fall across sentences, then cut at its
// pauses into one piece per caption, and each piece starts where its caption does.
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const { beats, voice, speed } = JSON.parse(readFileSync(join(here, 'script.json'), 'utf8'));
const out = join(process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge'), 'audio', voice);
const cli = join(here, 'node_modules', 'hyperframes', 'bin', 'hyperframes.mjs');
const env = { ...process.env, HYPERFRAMES_NO_TELEMETRY: '1', DO_NOT_TRACK: '1' };
mkdirSync(out, { recursive: true });

// Spellings that make the voice say these words properly. The captions keep the real words.
const SAY = { CISO: 'seeso', Lucia: 'Loo-seea', Ibarra: 'ee-Bahra', Marisol: 'Mari-sol', Vega: 'Vayga' };
const spoken = (text) => text.replace(/\b(CISO|Lucia|Ibarra|Marisol|Vega)\b/g, (word) => SAY[word]);

function ffmpeg(args) {
  const run = spawnSync('ffmpeg', ['-hide_banner', '-nostats', ...args], { encoding: 'utf8', maxBuffer: 1 << 26 });
  if (run.status !== 0) throw new Error(run.stderr);
  return run.stderr;
}

/** The pauses in a recording, as [start, end] seconds. */
function pauses(file) {
  const log = ffmpeg(['-i', file, '-af', 'silencedetect=noise=-45dB:d=0.08', '-f', 'null', '-']);
  const starts = [...log.matchAll(/silence_start: (-?[\d.]+)/g)].map((m) => Math.max(0, Number(m[1])));
  const ends = [...log.matchAll(/silence_end: ([\d.]+)/g)].map((m) => Number(m[1]));
  return starts.map((start, i) => [start, ends[i] ?? Infinity]);
}

const pieces = [];
const timing = {};
let free = 0; // the next moment the voice is free, on the video's clock
for (const beat of beats) {
  // Two or three sentences at a time: enough for a natural rise and fall, and short enough for the voice to read in
  // one go (it splits longer text itself, and the pause at the split is lost). A sentence is never split.
  const chunks = [];
  for (const caption of beat.captions) {
    const last = chunks.at(-1);
    const size = last?.reduce((n, c) => n + c.text.length, 0);
    if (last && (!/[.?!]$/.test(last.at(-1).text) || size + caption.text.length <= 180)) last.push(caption);
    else chunks.push([caption]);
  }

  const cuts = [];
  chunks.forEach((chunk, n) => {
    const file = join(out, `${beat.id}-part${n + 1}.wav`);
    const texts = chunk.map((c) => spoken(c.text));
    const run = spawnSync(process.execPath, [cli, 'tts', texts.join(' '), '--voice', voice, '--speed', String(speed), '--output', file], { env, encoding: 'utf8' });
    if (run.status !== 0) throw new Error(`${beat.id}: ${run.stderr || run.stdout}`);
    const total = Number(spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file], { encoding: 'utf8' }).stdout);

    const quiet = pauses(file);
    const first = quiet[0]?.[0] === 0 ? quiet[0][1] : 0;
    const last = quiet.at(-1)?.[1] >= total - 0.05 ? quiet.at(-1)[0] : total;
    const inner = quiet.filter(([s, e]) => s > first && e < last);
    // Each caption ends at a pause near where its share of the text says it should, the longer the better.
    const length = texts.reduce((sum, t) => sum + t.length, 0);
    let before = 0;
    let from = first;
    texts.forEach((text, i) => {
      before += text.length;
      if (i === texts.length - 1) return cuts.push({ file, start: from, end: last });
      const expected = first + ((last - first) * before) / length;
      const score = ([s, e]) => Math.abs((s + e) / 2 - expected) - 2 * (e - s);
      const pause = inner.filter(([s]) => s > from + 0.3).sort((a, b) => score(a) - score(b))[0];
      if (!pause) throw new Error(`${beat.id}: no pause found after "${text}"`);
      cuts.push({ file, start: from, end: pause[0] });
      from = pause[1];
    });
  });

  // Each caption's voice starts where its caption does. If the voice is still speaking, it follows after a natural
  // breath, even across a change of scene, so nothing is rushed or cut short.
  beat.captions.forEach((caption, i) => {
    const speech = cuts[i].end - cuts[i].start;
    const on = Math.max(beat.start + caption.at, free);
    free = on + speech + (/[.?!]$/.test(caption.text) ? 0.35 : 0.15);
    const name = `${beat.id}-${i + 1}`;
    timing[name] = { at: Math.round((on - beat.start) * 100) / 100, length: Math.round(speech * 100) / 100 };
    // A little room around the voice, so soft starts and endings aren't clipped.
    const start = Math.max(0, cuts[i].start - 0.08);
    pieces.push({ file: cuts[i].file, start, end: cuts[i].end + 0.12, on: on - (cuts[i].start - start) });
    const late = on - beat.start - caption.at;
    const spill = on + speech - beat.start - beat.duration;
    console.log(`${name.padEnd(10)} at ${(on - beat.start).toFixed(2).padStart(5)}s  speech ${speech.toFixed(2)}s${late > 0.01 ? `  ${late.toFixed(2)}s after plan` : ''}${spill > 0 ? `  runs ${spill.toFixed(2)}s into the next scene` : ''}  ${caption.text}`);
  });
}
if (free - 0.35 > beats.at(-1).start + beats.at(-1).duration) throw new Error('The narration is longer than the video.');

// Lay every piece on one track, then finish it: trim rumble, even out the level, and set a standard web loudness.
const seconds = beats.at(-1).start + beats.at(-1).duration;
const inputs = [...new Set(pieces.map((p) => p.file))];
const chains = pieces.map((p, i) => `[${inputs.indexOf(p.file)}:a]atrim=${p.start.toFixed(3)}:${p.end.toFixed(3)},asetpts=PTS-STARTPTS,` +
  `afade=t=in:d=0.01,afade=t=out:st=${(p.end - p.start - 0.04).toFixed(3)}:d=0.04,aresample=48000,adelay=${Math.round(p.on * 1000)}:all=1[p${i}]`);
const mix = join(out, 'mix.wav');
ffmpeg(['-y', ...inputs.flatMap((f) => ['-i', f]), '-filter_complex',
  `${chains.join(';')};${pieces.map((_, i) => `[p${i}]`).join('')}amix=inputs=${pieces.length}:normalize=0,apad=whole_dur=${seconds},atrim=0:${seconds},` +
  'highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=2[out]', '-map', '[out]', '-ac', '1', mix]);
const LOUDNESS = 'loudnorm=I=-16:TP=-1.5:LRA=11';
const report = ffmpeg(['-i', mix, '-af', `${LOUDNESS}:print_format=json`, '-f', 'null', '-']);
const measured = JSON.parse(report.match(/\{[^{}]*"target_offset"[^{}]*\}/)[0]);
ffmpeg(['-y', '-i', mix, '-af', `${LOUDNESS}:linear=true:measured_I=${measured.input_i}:measured_TP=${measured.input_tp}:` +
  `measured_LRA=${measured.input_lra}:measured_thresh=${measured.input_thresh}:offset=${measured.target_offset},aresample=48000`, join(out, 'narration.wav')]);
writeFileSync(join(out, 'timing.json'), JSON.stringify(timing, null, 1));
console.log(`Saved ${join(out, 'narration.wav')}`);
