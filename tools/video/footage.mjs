// Gets the satellite footage for beats 1 and 11, into %USERPROFILE%\Videos\ClaimSurge\footage.
// Source: NOAA NESDIS, "2022 Hurricane Imagery", Hurricane Ian, GOES-East natural color:
//   https://www.nesdis.noaa.gov/2022-hurricane-imagery
// Terms: "All video, images and satellite depictions are open source and available for download.
// Please credit NOAA" (https://www.nesdis.noaa.gov/about/contact-us/media-inquiries).
// The video credits it on screen, and the crop leaves out the NOAA logo.
import { spawnSync } from 'node:child_process';
import { createWriteStream, existsSync, mkdirSync, renameSync } from 'node:fs';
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

// The Gulf and Florida, cut from the 4K frame: Ian nears southwest Florida (beat 1), then crosses it (beat 11).
const crop = 'crop=1920:1080:550:420';
for (const [name, start, length, filter] of [
  ['ian-beat1.mp4', 14, 13, `${crop},setpts=PTS*15/13,fps=30`],
  ['ian-beat11.mp4', 19, 10, `${crop},fps=30`],
]) {
  const run = spawnSync('ffmpeg', ['-v', 'error', '-y', '-ss', String(start), '-t', String(length), '-i', source,
    '-vf', filter, '-an', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-g', '30', join(folder, name)], { stdio: 'inherit' });
  if (run.status !== 0) throw new Error(`ffmpeg failed on ${name}`);
  console.log(`Made ${join(folder, name)}`);
}
