// Text to speech with Azure's HD voices, through the project's Foundry resource, signed in as you (no keys).
// Needs two settings, never written to the repository:
//   CLAIMSURGE_SPEECH_ENDPOINT   the resource's own address, https://<name>.cognitiveservices.azure.com
//   CLAIMSURGE_SUBSCRIPTION      the subscription it is in
// The token comes from `az login` and stays in memory.
// Microsoft Learn: "Text to speech REST API" and "High-definition voices in Azure Speech".
import { spawnSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';

const setting = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} (see the top of azure-tts.mjs).`);
  return value.replace(/\/+$/, '');
};

let cached;
function token() {
  if (cached && Date.now() - cached.at < 5 * 60_000) return cached.value;
  const run = spawnSync(`az account get-access-token --resource https://cognitiveservices.azure.com --subscription "${setting('CLAIMSURGE_SUBSCRIPTION')}" --query accessToken -o tsv`,
    { shell: true, encoding: 'utf8' });
  if (run.status !== 0 || !run.stdout.trim()) throw new Error(`No Azure token. Run az login, then try again. ${run.stderr.trim()}`);
  cached = { value: run.stdout.trim(), at: Date.now() };
  return cached.value;
}

async function call(path, options = {}) {
  const response = await fetch(`${setting('CLAIMSURGE_SPEECH_ENDPOINT')}/tts/cognitiveservices/${path}`, {
    ...options,
    headers: { Authorization: `Bearer ${token()}`, 'User-Agent': 'claimsurge-video', ...options.headers },
  });
  if (!response.ok) throw new Error(`Speech ${path}: ${response.status} ${response.statusText} ${await response.text()}`);
  return response;
}

export const voices = async () => (await call('voices/list')).json();

const xml = (text) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/'/g, '&apos;');

/** Speaks `sentences` with an HD voice into a 48 kHz WAV file, with a breath of `pause` ms between them. `say` maps
 * words the voice should read differently. */
export async function speak(sentences, file, { voice, temperature = 0.8, say = {}, pause = 0 }) {
  let body = sentences.map(xml).join(pause ? ` <break time="${pause}ms"/> ` : ' ');
  for (const [word, alias] of Object.entries(say)) body = body.replace(new RegExp(`\\b${word}\\b`, 'g'), `<sub alias="${xml(alias)}">${word}</sub>`);
  const ssml = `<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US"><voice name="${voice}" parameters="temperature=${temperature}">${body}</voice></speak>`;
  const response = await call('v1', {
    method: 'POST',
    headers: { 'Content-Type': 'application/ssml+xml', 'X-Microsoft-OutputFormat': 'riff-48khz-16bit-mono-pcm' },
    body: ssml,
  });
  writeFileSync(file, Buffer.from(await response.arrayBuffer()));
  return ssml.length;
}
