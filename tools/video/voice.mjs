// Speaks script.json with an Azure HD voice (see azure-tts.mjs for its two settings) and sets the video's timing to it.
// Usage: node voice.mjs. Writes narration.wav and timing.json to %USERPROFILE%\Videos\ClaimSurge\audio\<voice>.
// Each beat is one request, so the voice keeps its own rhythm; its captions start at the voice's natural pauses.
// A beat is only sent again when its words or the voice change, so running it again costs nothing.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { speak } from './azure-tts.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const { beats, voice, temperature, say, pause } = JSON.parse(readFileSync(join(here, 'script.json'), 'utf8'));
const home = process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge');
const out = join(home, 'audio', voice.replace(/[^\w-]+/g, '_'));
mkdirSync(out, { recursive: true });

function ffmpeg(args) {
  const run = spawnSync('ffmpeg', ['-hide_banner', '-nostats', ...args], { encoding: 'utf8', maxBuffer: 1 << 26 });
  if (run.status !== 0) throw new Error(run.stderr);
  return run.stderr;
}
const duration = (file) => Number(spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file], { encoding: 'utf8' }).stdout);
/** The pauses in a recording, as [start, end] seconds. */
function pauses(file) {
  const log = ffmpeg(['-i', file, '-af', 'silencedetect=noise=-45dB:d=0.08', '-f', 'null', '-']);
  const starts = [...log.matchAll(/silence_start: (-?[\d.]+)/g)].map((m) => Math.max(0, Number(m[1])));
  const ends = [...log.matchAll(/silence_end: ([\d.]+)/g)].map((m) => Number(m[1]));
  return starts.map((start, i) => [start, ends[i] ?? Infinity]);
}

/** Where each caption is spoken. Captions end at pauses, all chosen together so that each gets about the time its words
 * need; a caption that ends a sentence prefers a long pause, which is where the voice takes a breath. */
function captionSpans(file, captions) {
  const total = duration(file);
  const quiet = pauses(file);
  const first = quiet[0]?.[0] <= 0.01 ? quiet[0][1] : 0;
  const last = quiet.at(-1)?.[1] >= total - 0.05 ? quiet.at(-1)[0] : total;
  const ends = [...quiet.filter(([s, e]) => s > first && e < last), [last, last]];
  const rate = (last - first) / captions.reduce((sum, t) => sum + t.length, 0);
  const cost = (text, from, [s, e]) => Math.abs(s - from - text.length * rate) - (/[.?!:]$/.test(text) ? 3 : 1) * (e - s);
  // best[k]: the cheapest way for the captions so far to end at ends[k].
  let best = ends.map((end) => ({ cost: cost(captions[0], first, end), path: [end] }));
  for (const text of captions.slice(1)) {
    best = ends.map((end, k) => best.slice(0, k).filter((way) => way.path).reduce((pick, way) => {
      const c = way.cost + cost(text, way.path.at(-1)[1], end);
      return c < pick.cost ? { cost: c, path: [...way.path, end] } : pick;
    }, { cost: Infinity }));
  }
  const { path } = best.at(-1); // the last caption ends when the voice does
  if (!path) throw new Error(`${file}: fewer pauses than captions`);
  return { first, last, spans: path.map(([s], i) => [i ? path[i - 1][1] : first, s]) };
}

const timing = { beats: {} };
const pieces = [];
let start = 0;
let sent = 0;
for (const beat of beats) {
  const file = join(out, `${beat.id}.wav`);
  // Captions that finish a sentence are followed by a breath.
  const sentences = beat.captions.reduce((all, text, i) => {
    if (i && !/[.?!:]$/.test(beat.captions[i - 1])) all[all.length - 1] += ` ${text}`;
    else all.push(text);
    return all;
  }, []);
  const signature = JSON.stringify([voice, temperature, say, pause, sentences]);
  if (!existsSync(file) || !existsSync(`${file}.txt`) || readFileSync(`${file}.txt`, 'utf8') !== signature) {
    sent += await speak(sentences, file, { voice, temperature, say, pause });
    writeFileSync(`${file}.txt`, signature);
  }
  const { first, last, spans } = captionSpans(file, beat.captions);
  const length = Math.round(Math.ceil((beat.lead + last - first + beat.tail) * 30) / 30 * 1000) / 1000;
  timing.beats[beat.id] = {
    start: Math.round(start * 1000) / 1000,
    duration: length,
    captions: spans.map(([a, b]) => ({ at: Math.round((beat.lead + a - first) * 100) / 100, length: Math.round((b - a) * 100) / 100 })),
  };
  const from = Math.max(0, first - 0.1);
  pieces.push({ file, from, to: last + 0.35, on: start + beat.lead - (first - from) });
  console.log(`${beat.id.padEnd(8)} starts ${start.toFixed(2).padStart(6)}s  lasts ${length.toFixed(2).padStart(5)}s  speech ${(last - first).toFixed(2)}s`);
  start += length;
}
timing.total = Math.round(start * 1000) / 1000;

// Lay every beat's voice on one track and set a standard web loudness.
const chains = pieces.map((p, i) => `[${i}:a]atrim=${p.from.toFixed(3)}:${p.to.toFixed(3)},asetpts=PTS-STARTPTS,` +
  `afade=t=in:d=0.02,afade=t=out:st=${(p.to - p.from - 0.06).toFixed(3)}:d=0.06,aresample=48000,adelay=${Math.round(p.on * 1000)}:all=1[p${i}]`);
const mix = join(out, 'mix.wav');
ffmpeg(['-y', ...pieces.flatMap((p) => ['-i', p.file]), '-filter_complex',
  `${chains.join(';')};${pieces.map((_, i) => `[p${i}]`).join('')}amix=inputs=${pieces.length}:normalize=0,apad=whole_dur=${timing.total},atrim=0:${timing.total},highpass=f=60[out]`,
  '-map', '[out]', '-ac', '1', mix]);
const LOUDNESS = 'loudnorm=I=-16:TP=-1.5:LRA=11';
const report = ffmpeg(['-i', mix, '-af', `${LOUDNESS}:print_format=json`, '-f', 'null', '-']);
const measured = JSON.parse(report.match(/\{[^{}]*"target_offset"[^{}]*\}/)[0]);
ffmpeg(['-y', '-i', mix, '-af', `${LOUDNESS}:linear=true:measured_I=${measured.input_i}:measured_TP=${measured.input_tp}:` +
  `measured_LRA=${measured.input_lra}:measured_thresh=${measured.input_thresh}:offset=${measured.target_offset},aresample=48000`, join(out, 'narration.wav')]);
writeFileSync(join(out, 'timing.json'), JSON.stringify(timing, null, 1));
console.log(`Total ${Math.floor(timing.total / 60)}:${String(Math.round(timing.total % 60)).padStart(2, '0')} (${timing.total.toFixed(1)}s); ${sent} characters sent`);
