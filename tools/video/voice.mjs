// Speaks every caption in script.json with a free local voice (Kokoro, via HyperFrames) and reports each length.
// Usage: node voice.mjs [voice]. Audio goes outside the repository, to %USERPROFILE%\Videos\ClaimSurge\audio.
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const voice = process.argv[2] ?? 'af_heart';
const out = join(process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge'), 'audio', voice);
const cli = join(here, 'node_modules', 'hyperframes', 'bin', 'hyperframes.mjs');
const env = { ...process.env, HYPERFRAMES_NO_TELEMETRY: '1', DO_NOT_TRACK: '1' };
const { beats } = JSON.parse(readFileSync(join(here, 'script.json'), 'utf8'));
mkdirSync(out, { recursive: true });

const lengths = {};
for (const beat of beats) {
  beat.captions.forEach((caption, i) => {
    const name = `${beat.id}-${i + 1}`;
    const file = join(out, `${name}.wav`);
    const run = spawnSync(process.execPath, [cli, 'tts', caption.text, '--voice', voice, '--output', file], { env, encoding: 'utf8' });
    if (run.status !== 0) throw new Error(`${name}: ${run.stderr || run.stdout}`);
    const probe = spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file], { encoding: 'utf8' });
    lengths[name] = Math.round(Number(probe.stdout) * 100) / 100;
    const next = beat.captions[i + 1]?.at ?? beat.duration;
    const room = next - caption.at;
    console.log(`${name.padEnd(10)} at ${String(caption.at).padStart(5)}s  speech ${lengths[name].toFixed(2)}s  room ${room.toFixed(2)}s${lengths[name] > room ? '  TOO LONG' : ''}`);
  });
}
writeFileSync(join(out, 'lengths.json'), JSON.stringify(lengths, null, 2));
