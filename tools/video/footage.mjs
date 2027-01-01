// Gets the video's footage ready, in %USERPROFILE%\Videos\ClaimSurge\footage.
// Beats 1 and 11: the satellite view, from NOAA NESDIS, "2022 Hurricane Imagery", Hurricane Ian, GOES-East:
//   https://www.nesdis.noaa.gov/2022-hurricane-imagery
// Terms: "All video, images and satellite depictions are open source and available for download.
// Please credit NOAA" (https://www.nesdis.noaa.gov/about/contact-us/media-inquiries).
// The video credits it on screen, and the crop leaves out the NOAA logo.
// Beats 6 to 9: the app recordings from record.mjs (the hosted copy's and Dana's questions), turned into MP4s that can
// be jumped to at any moment.
import { spawnSync } from 'node:child_process';
import { createWriteStream, existsSync, mkdirSync, readFileSync, renameSync, statSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';

const SOURCE = 'https://www.nesdis.noaa.gov/s3/2023-09/Hurricane_Ian_2022_09.mp4';
const folder = join(process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge'), 'footage');
const source = join(folder, 'noaa-ian-2022.mp4');
mkdirSync(folder, { recursive: true });

if (!existsSync(source)) {
  const response = await fetch(SOURCE);
  if (!response.ok) throw new Error(`${response.status} from ${SOURCE}`);
  await pipeline(Readable.fromWeb(response.body), createWriteStream(`${source}.part`));
  renameSync(`${source}.part`, source);
}

// Writes an MP4 with a keyframe every second.
function mp4(input, output, { start, length, filter, quality = 18 } = {}) {
  const cut = start === undefined ? [] : ['-ss', String(start), '-t', String(length)];
  const run = spawnSync('ffmpeg', ['-v', 'error', '-y', ...cut, '-i', input, ...(filter ? ['-vf', filter] : []),
    '-an', '-c:v', 'libx264', '-crf', String(quality), '-pix_fmt', 'yuv420p', '-g', '30', output], { stdio: 'inherit' });
  if (run.status !== 0) throw new Error(`ffmpeg failed on ${output}`);
  console.log(`Made ${output}`);
}

// The Gulf and Florida, cut from the 4K frame: Ian nears southwest Florida (beat 1), then crosses it (beat 11). Slowed
// a little, so each lasts longer than its beat.
const crop = 'crop=1920:1080:550:420';
mp4(source, join(folder, 'ian-beat1.mp4'), { start: 14, length: 13, filter: `${crop},setpts=PTS*16/13,fps=30` });
mp4(source, join(folder, 'ian-beat11.mp4'), { start: 12.5, length: 20, filter: `${crop},setpts=PTS*28/20,fps=30` });

for (const take of ['app', 'assistant']) {
  const list = join(folder, take, 'clips.json');
  if (!existsSync(list)) continue;
  mkdirSync(join(folder, 'app-mp4'), { recursive: true });
  for (const { name, file } of JSON.parse(readFileSync(list, 'utf8'))) {
    const to = join(folder, 'app-mp4', `${name}.mp4`);
    if (!existsSync(to) || statSync(to).mtimeMs < statSync(join(folder, take, file)).mtimeMs) mp4(join(folder, take, file), to, { quality: 16 });
  }
}
