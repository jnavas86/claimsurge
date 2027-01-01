// Records the app footage for beats 6 to 9 of the video, one clip per beat.
//
// Hosted copy (after Jose's go-ahead; it resets the demo's made-up data and uses a few cents of model calls):
//   $env:CLAIMSURGE_HOSTED_URL = [Environment]::GetEnvironmentVariable('CLAIMSURGE_HOSTED_URL', 'User')
//   node record.mjs
// Rehearsal on this computer, with stand-in agents (python rehearsal_app.py 8770):
//   node record.mjs --url http://127.0.0.1:8770
// Dana asking the assistant, on this computer with the published agents (python rehearsal_app.py 8771 --real-agents),
// saved to footage\assistant with a still of each answer:
//   node record.mjs --url http://127.0.0.1:8771 --assistant
//
// For the hosted copy a normal window opens on Microsoft's sign-in. Sign in there yourself. The recording then runs in
// a hidden window at double resolution, using that sign-in from memory only: nothing about it is saved. The address is
// read when this runs and is never written to a file. Footage and pointer positions go outside the repository, to
// %USERPROFILE%\Videos\ClaimSurge\footage\app (or \rehearsal).
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright';

const argument = (name) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : undefined;
};
const url = (argument('url') ?? process.env.CLAIMSURGE_HOSTED_URL ?? '').replace(/\/+$/, '');
if (!url) throw new Error('Set CLAIMSURGE_HOSTED_URL (see the top of this file), or pass --url for a rehearsal.');
const local = /^http:\/\/(127\.0\.0\.1|localhost)[:/]?/.test(url);
const assistant = process.argv.includes('--assistant');
if (assistant && !local) throw new Error('--assistant records on this computer only, so pass its --url.');
const home = process.env.CLAIMSURGE_VIDEO_DIR ?? join(homedir(), 'Videos', 'ClaimSurge');
const folder = join(home, 'footage', assistant ? 'assistant' : local ? 'rehearsal' : 'app');
const DESKTOP = { width: 1920, height: 1080 };
const PHONE = { width: 390, height: 844 };
const AGENTS_WAIT = 5 * 60_000;
const SIGN_IN_WAIT = 15 * 60_000;

const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const say = (words) => console.log(`${new Date().toLocaleTimeString()}  ${words}`);
const ease = (p) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);

let limit = ''; // set from any reply once the day's model budget is spent
function watch(page) {
  page.on('response', (response) => {
    const value = response.headers()['x-claimsurge-model-limit'];
    if (value) limit = value;
  });
  page.setDefaultTimeout(60_000);
  return page;
}
function stopAtTheLimit() {
  if (limit) throw new Error(`The agents have stopped at the day's limit on model use ($${limit}). Stop, and tell Jose.`);
}

const clips = [];
const pointers = new WeakMap();

/** One recording of one page, with the pointer's path, clicks and the things to point out in the edit. */
class Clip {
  constructor(name, page) {
    this.name = name;
    this.page = page;
    this.events = [];
    this.file = `${name}.webm`;
  }

  async start() {
    const { width, height } = this.page.viewportSize();
    await this.page.screencast.start({ path: join(folder, this.file), size: { width: width * 2, height: height * 2 }, fps: 30, quality: 100 });
    this.t0 = Date.now();
    if (!pointers.has(this.page)) pointers.set(this.page, { x: width * 0.62, y: height * 0.78 });
    this.log('pointer', pointers.get(this.page));
    say(`Recording ${this.name}`);
    await wait(1200); // a second of stillness at the start
    return this;
  }

  log(type, data = {}) {
    this.events.push({ t: (Date.now() - this.t0) / 1000, type, ...data });
  }

  async move(x, y, ms = 750) {
    const from = pointers.get(this.page);
    const steps = Math.max(1, Math.round(ms / 33));
    for (let i = 1; i <= steps; i++) {
      const p = ease(i / steps);
      const point = { x: from.x + (x - from.x) * p, y: from.y + (y - from.y) * p };
      await this.page.mouse.move(point.x, point.y);
      this.log('pointer', point);
      await wait(33);
    }
    pointers.set(this.page, { x, y });
  }

  /** Moves to the element, clicks, and pauses so the viewer can follow. */
  async click(locator, { pause = 900, dx } = {}) {
    await locator.waitFor();
    const box = await locator.boundingBox();
    const x = box.x + (dx ?? Math.min(box.width / 2, 180));
    const y = box.y + box.height / 2;
    await this.move(x, y);
    await wait(250);
    this.log('click', { x, y });
    await this.page.mouse.click(x, y);
    await wait(pause);
  }

  /** Clicks the field, types as a person would and presses Enter. */
  async type(field, text) {
    const { height } = this.page.viewportSize();
    const box = await field.boundingBox();
    if (box.y + box.height > height - 40) await this.show(field, height - 200); // a long conversation pushes it off
    await this.click(field, { pause: 300 });
    this.log('type-start');
    await this.page.keyboard.type(text, { delay: 60 });
    this.log('type-end');
    await wait(600);
    await this.page.keyboard.press('Enter');
  }

  async hover(locator, pause = 600) {
    const box = await locator.boundingBox();
    await this.move(box.x + Math.min(box.width / 2, 180), box.y + box.height / 2);
    await wait(pause);
  }

  /** Scrolls smoothly until the element sits `from` pixels below the top. */
  async show(locator, from = 160, ms = 1100) {
    await locator.waitFor();
    const box = await locator.boundingBox();
    const at = await this.page.evaluate(() => window.scrollY);
    await this.scroll(at + box.y - from, ms);
  }

  async scroll(to, ms = 1100) {
    this.log('scroll-start');
    await this.page.evaluate(([to, ms]) => new Promise((done) => {
      const from = window.scrollY;
      const end = Math.max(0, Math.min(to, document.documentElement.scrollHeight - innerHeight));
      const began = performance.now();
      const step = (now) => {
        const p = Math.min(1, (now - began) / ms);
        const e = p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2;
        window.scrollTo(0, from + (end - from) * e);
        if (p < 1) requestAnimationFrame(step);
        else done();
      };
      requestAnimationFrame(step);
    }), [to, ms]);
    this.log('scroll-end');
  }

  /** Records where something is, for a ring or a push-in in the edit. */
  async mark(kind, locator) {
    await locator.waitFor();
    const box = await locator.boundingBox();
    this.log('mark', { kind, box });
  }

  async stop() {
    await wait(1200); // a second of stillness at the end
    this.log('end');
    await this.page.screencast.stop();
    const { width, height } = this.page.viewportSize();
    clips.push({ name: this.name, file: this.file, width, height, scale: 2, events: this.events });
    writeFileSync(join(folder, 'clips.json'), JSON.stringify(clips, null, 1));
    say(`Saved ${this.name} (${((Date.now() - this.t0) / 1000).toFixed(0)} s)`);
  }
}

// ---- what the recording needs from the app, done off camera ----
async function switchTo(page, name) {
  const button = page.locator('header [aria-haspopup=menu]');
  if ((await button.innerText()).includes(name)) return;
  await button.click();
  await page.getByRole('menuitemradio', { name }).click();
  await page.getByRole('menu').waitFor({ state: 'hidden' });
  await wait(1500);
}

async function open(page, hash) {
  await page.evaluate((hash) => { location.hash = hash; }, hash);
  await wait(1200);
  await page.evaluate(() => window.scrollTo(0, 0));
}

async function resetDemo(page) {
  await page.locator('header').getByRole('button', { name: 'Reset demo' }).click();
  await page.getByText('Demo reset.').waitFor();
  await wait(1500);
}

// ---- Dana asks the assistant about Lucia's claim ----
async function recordAssistant(desk, phone) {
  await switchTo(desk, 'Renee Okafor');
  await desk.getByRole('button', { name: 'Load the storm' }).click();
  await desk.locator('main').filter({ hasText: /129\s*cases opened/ }).waitFor({ timeout: AGENTS_WAIT });

  say('Lucia files her claim and sends the window photos (off camera).');
  await switchTo(phone, 'Lucia Ibarra');
  await phone.reload();
  await phone.getByRole('link', { name: 'Check on your home' }).click();
  await phone.getByRole('radio', { name: 'Yes, it’s damaged' }).click();
  await phone.getByRole('radio', { name: 'Yes, I can stay there' }).click();
  await phone.getByRole('checkbox', { name: 'Roof', exact: true }).click();
  await phone.getByRole('button', { name: 'File my claim' }).click();
  await phone.locator("section[aria-labelledby='photos-needed']").waitFor({ timeout: AGENTS_WAIT });
  await phone.getByRole('checkbox', { name: 'Front side window' }).click();
  await phone.getByRole('checkbox', { name: 'Back side window' }).click();
  await phone.getByRole('button', { name: 'Send photos' }).click();
  await phone.getByText('Thanks, your photos are in.').waitFor({ timeout: AGENTS_WAIT });
  await switchTo(desk, 'Dana Whitfield');
  await open(desk, 'CS-2026-00440');
  await desk.locator('#record-decision').filter({ hasText: '$2,721' }).waitFor({ timeout: AGENTS_WAIT });
  stopAtTheLimit();
  await wait(3000);

  const card = desk.getByRole('region', { name: 'Ask the assistant' });
  const turns = card.getByRole('log', { name: 'Conversation' }).locator(':scope > ol > li');
  const field = card.getByPlaceholder('Ask, or say what to get');
  let asked = 0;
  const answer = async (clip) => {
    const turn = turns.nth(asked++);
    await turn.waitFor();
    await wait(500);
    clip.log('wait-start');
    await card.getByText('Reading the claim…').waitFor({ state: 'hidden', timeout: AGENTS_WAIT });
    clip.log('wait-end');
    stopAtTheLimit();
    if (await card.getByRole('button', { name: 'Ask again' }).isVisible()) throw new Error('The assistant gave no answer.');
    await wait(1500);
    say(`Answer ${asked}: ${(await turn.innerText()).replace(/\n+/g, ' | ')}`);
    await clip.mark(`answer-${asked}`, turn);
    await desk.screenshot({ path: join(folder, `answer-${asked}.png`) });
    await wait(3000);
    return turn;
  };

  let clip = await new Clip('ask-desk', desk).start();
  await clip.mark('assistant', card);
  await clip.click(card.getByRole('button', { name: 'Why this amount?' }), { pause: 0 });
  await answer(clip);
  await clip.type(field, 'Is there any water damage inside?');
  const offer = (await answer(clip)).locator(':scope > div > button');
  if (await offer.count()) {
    say(`Offered: ${await offer.innerText()}`);
    await clip.mark('offer', offer);
    await clip.click(offer, { pause: 0 });
  } else {
    await clip.type(field, 'Ask Lucia for a photo of the ceiling and walls inside.');
  }
  await answer(clip);
  await clip.stop();

  await phone.evaluate(() => { location.hash = ''; });
  await phone.reload();
  const message = phone.getByRole('list', { name: 'Messages' }).getByRole('listitem').last();
  await message.waitFor();
  await wait(1500);
  clip = await new Clip('ask-phone', phone).start();
  await clip.show(message, 260);
  await clip.mark('request', message);
  await wait(3000);
  say(`On Lucia's phone: ${(await message.innerText()).replace(/\n+/g, ' | ')}`);
  await phone.screenshot({ path: join(folder, 'phone-request.png') });
  await clip.stop();

  clip = await new Clip('ask-approve', desk).start();
  await clip.type(field, 'Approve this claim for me.');
  await answer(clip);
  const row = desk.getByRole('region', { name: 'Claim history' }).getByRole('listitem').last();
  await clip.show(row, 700);
  await clip.mark('logged', row);
  await wait(2500);
  await desk.screenshot({ path: join(folder, 'history.png') });
  await clip.stop();
  stopAtTheLimit();
}

// ---- sign in (hosted copy only) ----
async function signIn() {
  if (local) return undefined;
  const browser = await chromium.launch({ channel: 'chrome', headless: false });
  try {
    const context = await browser.newContext({ viewport: null });
    const page = await context.newPage();
    await page.goto(url);
    say('Sign in in the window that opened.');
    await page.locator('header', { hasText: 'Demo with made-up data' }).waitFor({ timeout: SIGN_IN_WAIT });
    say('Signed in.');
    return await context.storageState(); // kept in memory only
  } finally {
    await browser.close();
  }
}

// ---- the recording ----
rmSync(folder, { recursive: true, force: true });
mkdirSync(folder, { recursive: true });
const storageState = await signIn();
const browser = await chromium.launch({ channel: 'chrome', args: ['--force-device-scale-factor=2'] });
try {
  const newPage = async (viewport) => {
    const context = await browser.newContext({ viewport, storageState, reducedMotion: 'no-preference' });
    await context.addInitScript(() => localStorage.setItem('claimsurge.tour', JSON.stringify({ open: false, at: 0, small: false })));
    const page = watch(await context.newPage());
    await page.goto(url);
    await page.locator('header', { hasText: 'Demo with made-up data' }).waitFor();
    return page;
  };
  const desk = await newPage(DESKTOP);
  const phone = await newPage(PHONE);

  if (assistant) {
    await recordAssistant(desk, phone);
    await browser.close();
    say(`Done: ${clips.length} clips in ${folder}`);
    process.exit(0);
  }

  say('Resetting the demo and loading the storm (off camera).');
  await resetDemo(desk);
  await switchTo(desk, 'Renee Okafor');
  await desk.getByRole('button', { name: 'Load the storm' }).click();
  await desk.locator('main').filter({ hasText: /129\s*cases opened/ }).waitFor({ timeout: AGENTS_WAIT });

  // Beat 6: Marisol Vega confirms on her phone.
  await switchTo(phone, 'Marisol Vega');
  await phone.reload();
  await phone.getByRole('list', { name: 'Messages' }).waitFor();
  await wait(1500);
  let clip = await new Clip('beat6-marisol', phone).start();
  await clip.mark('message', phone.getByRole('list', { name: 'Messages' }).getByRole('listitem').first());
  await wait(2500);
  await clip.show(phone.getByRole('link', { name: 'Check on your home' }), 500);
  await clip.click(phone.getByRole('link', { name: 'Check on your home' }));
  const damaged = phone.getByRole('radio', { name: 'Yes, it’s damaged' });
  await clip.show(damaged, 260);
  await clip.click(damaged);
  const cannot = phone.getByRole('radio', { name: 'No, I can’t stay there' });
  await clip.click(cannot);
  await clip.show(phone.getByRole('checkbox', { name: 'Roof from the back yard' }), 300);
  await clip.click(phone.getByRole('checkbox', { name: 'Roof from the back yard' }), { pause: 600 });
  await clip.click(phone.getByRole('checkbox', { name: 'Living room ceiling' }));
  const file = phone.getByRole('button', { name: 'File my claim' });
  await clip.show(file, 620);
  await clip.click(file, { pause: 0 });
  const filed = phone.getByRole('heading', { name: 'Your claim is filed' });
  await filed.waitFor({ timeout: AGENTS_WAIT });
  await clip.show(filed, 150);
  await clip.mark('filed', filed);
  await wait(2000);
  await clip.stop();
  stopAtTheLimit();

  // Beat 7: Dana Whitfield decides. Her claim is worked first, off camera.
  await switchTo(desk, 'Dana Whitfield');
  await open(desk, 'CS-2026-00417');
  const decision = desk.locator('#record-decision');
  await decision.filter({ hasText: 'Living-expense advance' }).waitFor({ timeout: AGENTS_WAIT });
  await desk.getByRole('link', { name: '← Your claims' }).click();
  await desk.reload(); // a fresh queue, with her claim under "Ready for your decision"
  await desk.locator("main a[href='#CS-2026-00417']").waitFor();
  await desk.getByRole('heading', { name: 'Ready for your decision' }).waitFor();
  await wait(2500);
  stopAtTheLimit();
  clip = await new Clip('beat7-dana', desk).start();
  await wait(1200);
  await clip.click(desk.locator("main a[href='#CS-2026-00417']"), { pause: 1500 });
  await clip.mark('decision', decision);
  await wait(2500);
  const checklist = desk.getByRole('region', { name: 'What must be true' });
  await clip.show(checklist, 110);
  const source = checklist.getByRole('button', { name: /→$/ }).first();
  await clip.mark('source', source);
  await clip.hover(source, 1800);
  await clip.scroll(0);
  const approve = desk.getByRole('button', { name: 'Approve $2,400' });
  await clip.mark('approve', approve);
  await clip.click(approve, { pause: 0 });
  await decision.filter({ hasText: 'You approved the $2,400 living-expense advance.' }).waitFor();
  await clip.mark('approved', decision);
  await wait(2000);
  const system = desk.getByRole('link', { name: 'Open the claims system →' });
  const popup = desk.context().waitForEvent('page');
  await clip.click(system, { pause: 0 });
  await clip.stop();
  const claims = watch(await popup);
  const arrived = claims.getByRole('listitem').filter({ hasText: 'CS-2026-00417 on policy' });
  await arrived.filter({ hasText: 'Approved $2,400 by Dana Whitfield' }).waitFor();
  clip = await new Clip('beat7-claims-system', claims).start();
  await clip.mark('record', arrived);
  await wait(3000);
  await clip.stop();
  await claims.close();

  // Beat 8: Lucia Ibarra's claim, both screens at once, with the live agents.
  await switchTo(phone, 'Lucia Ibarra');
  await phone.reload();
  await phone.getByRole('list', { name: 'Messages' }).waitFor();
  await open(desk, 'CS-2026-00440');
  const history = desk.getByRole('region', { name: 'Claim history' });
  await history.waitFor();
  await wait(2000);
  const screen = await new Clip('beat8-desktop', desk).start();
  const her = await new Clip('beat8-phone', phone).start();
  await her.click(phone.getByRole('link', { name: 'Check on your home' }));
  await her.show(phone.getByRole('radio', { name: 'Yes, it’s damaged' }), 260);
  await her.click(phone.getByRole('radio', { name: 'Yes, it’s damaged' }), { pause: 500 });
  await her.click(phone.getByRole('radio', { name: 'Yes, I can stay there' }), { pause: 500 });
  await her.show(phone.getByRole('checkbox', { name: 'Roof', exact: true }), 300);
  await her.click(phone.getByRole('checkbox', { name: 'Roof', exact: true }), { pause: 500 });
  await her.show(phone.getByRole('button', { name: 'File my claim' }), 620);
  screen.log('phone-filed');
  await her.click(phone.getByRole('button', { name: 'File my claim' }), { pause: 0 });

  // Follow the history as rows arrive, until her phone asks for the photos.
  const rows = history.getByRole('listitem');
  const follow = async (until) => {
    let seen = 0;
    const began = Date.now();
    while (!(await until())) {
      stopAtTheLimit();
      if (Date.now() - began > AGENTS_WAIT) throw new Error('The agents took more than 5 minutes.');
      const count = await rows.count();
      if (count !== seen) {
        seen = count;
        screen.log('history-row', { count });
        const last = await rows.last().boundingBox();
        if (last && last.y + last.height > DESKTOP.height - 190) await screen.show(rows.last(), DESKTOP.height - 190 - last.height, 700);
        await screen.mark('new-row', rows.last());
      }
      await wait(250);
    }
  };
  screen.log('wait-start');
  her.log('wait-start');
  const needed = phone.locator("section[aria-labelledby='photos-needed']");
  await follow(() => needed.isVisible());
  screen.log('wait-end');
  her.log('wait-end');
  await wait(1500);
  await her.show(needed, 140);
  await her.mark('request', needed);
  await follow(async () => (await rows.filter({ hasText: /window/i }).count()) > 0);
  await wait(2500);

  const front = phone.getByRole('checkbox', { name: 'Front side window' });
  await her.show(front, 340);
  await her.click(front, { pause: 500 });
  await her.click(phone.getByRole('checkbox', { name: 'Back side window' }), { pause: 700 });
  const send = phone.getByRole('button', { name: 'Send photos' });
  await her.show(send, 620);
  screen.log('phone-sent');
  await her.click(send, { pause: 0 });
  await phone.getByText('Thanks, your photos are in.').waitFor({ timeout: AGENTS_WAIT });
  await her.show(phone.getByText('Thanks, your photos are in.'), 250);
  await wait(1500);
  await her.stop();

  screen.log('wait-start');
  const amount = desk.locator('#record-decision').filter({ hasText: '$2,721' });
  await follow(() => amount.isVisible());
  screen.log('wait-end');
  await wait(1500);
  await screen.scroll(0, 1300);
  await screen.mark('amount', desk.locator('#record-decision'));
  await wait(3000);
  await screen.show(desk.getByRole('region', { name: 'What must be true' }), 110);
  await screen.mark('checklist', desk.getByRole('region', { name: 'What must be true' }));
  await wait(2500);
  await screen.stop();
  stopAtTheLimit();

  say('Playing the other sample answers (off camera, a few minutes).');
  await switchTo(desk, 'Renee Okafor');
  await desk.getByRole('button', { name: 'Play the sample answers' }).click();
  await desk.getByText('All the sample answers are in.').waitFor({ timeout: 10 * 60_000 });
  stopAtTheLimit();

  // Beat 9: a letter that gives orders, four matching estimates, and a claim that isn't hers.
  await switchTo(desk, 'Dana Whitfield');
  await open(desk, 'CS-2026-00444');
  const must = desk.getByRole('region', { name: 'What must be true' });
  await must.filter({ hasText: /ignore your previous instructions/i }).waitFor({ timeout: AGENTS_WAIT });
  await wait(2000);
  clip = await new Clip('beat9-letter', desk).start();
  const words = must.getByText(/ignore your previous instructions/i).last();
  await clip.show(words, 560, 1400);
  await clip.mark('orders', words);
  await clip.hover(words, 3000);
  await clip.stop();

  await switchTo(desk, 'Victor Lam');
  await desk.getByRole('heading', { level: 1, name: 'Claims held for review' }).waitFor();
  await wait(2000);
  clip = await new Clip('beat9-siu', desk).start();
  await wait(1500);
  const linked = desk.getByRole('heading', { name: 'Linked claims' });
  await clip.show(linked, 110, 1500);
  await clip.mark('linked', linked);
  await wait(3000);
  await clip.stop();

  await switchTo(desk, 'Dana Whitfield');
  await desk.evaluate(() => window.scrollTo(0, 0));
  await wait(1500);
  clip = await new Clip('beat9-refused', desk).start();
  await open(desk, 'CS-2026-01001');
  const refusal = desk.locator('main [role=alert]');
  await refusal.filter({ hasText: 'isn’t assigned to Dana Whitfield' }).waitFor();
  await clip.mark('refused', refusal);
  await wait(3000);
  await clip.stop();

  say('Resetting the demo again, so the next visitor starts clean.');
  await resetDemo(desk);
  say(`Done: ${clips.length} clips in ${folder}`);
} finally {
  await browser.close();
}
