# ClaimSurge

**A hurricane brings an insurer 180,000 claims in a week. ClaimSurge has agents gather the evidence and move each claim forward, so an adjuster only decides.**

> Status: in build. This is a demo on made-up data, not a production system. Nothing below marked "to come" exists yet.
>
> Build progress: the Copilot setup is confirmed (skills, Microsoft Learn, project files).
> Azure is set up by `azd up` in West US 3: a web app, a Foundry project whose model is called without keys, and a budget alert. `scripts\check-azure.ps1` checks it.
> One agent can judge damage from a made-up before-and-after pair, with `gpt-6-luna`. The setup also deploys an image model for made-up pictures. [Results and their limits](docs/evaluation/model-choice.md).
> A coordinator and two specialist agents, defined in Foundry, work one made-up claim in about 22 seconds, against a 60-second limit. [Throwaway test and results](scripts/spikes/task3b/).
> Only invited people can open the hosted page: Microsoft sign-in with assignment required and no client secret. `scripts\invite-user.ps1` invites a person and assigns them.
> The app runs on your own computer and on the hosted copy: four demo roles, a reset button and one command for the checks.
> The supervisor loads the storm, which opens a case for each of the 129 homes in its path.
> Each case gets a first message. The demo policyholder answers on a phone view: confirming damage files a claim in the claims system, and "no damage" closes the case.
> Each claim carries an urgency and an evidence label, and the adjuster's queue puts the most urgent claims that are ready to decide first. A demo control plays the other sample policyholders' answers, marked as simulated. Both labels were right on 18 or 19 of the 20 made-up benchmark claims ([results, not a blind test](docs/evaluation/labels-benchmark.md)).
> The 20 sample claims have made-up, AI-generated pictures. [How they were made, what they cost and their limits](data/images/README.md).
> Each claim can get a checklist of five conditions with their evidence, and an amount with its source. Rules decide what they can, and one agent with no tools reads the pictures and uploads. On the 20 made-up benchmark claims, four conditions were right on all 20 and "the amount is right" on 19 of 20 in each of the latest three runs, after one picture and the expected answers for three claims were changed on seeing results ([benchmark, not a blind test](docs/evaluation/checklist-benchmark.md); `python -m tests.model.score_checklist` re-runs it, about $0.01).
> A coordinator agent chooses each claim's next step and asks a specialist. Every step is logged with whether a rule or an agent decided it, why and its cost, and no agent has a tool that approves, denies, reduces or pays. Two sample claims took under 20 seconds and $0.001 each ([both logs side by side](docs/evaluation/coordinator.md); `python -m tests.model.work_claims CS-2026-00435 CS-2026-00440` re-runs them).
> The coordinator now starts by itself when a policyholder confirms damage or sends a requested photo, and from the demo control, four claims at a time. On CS-2026-00440 it asked for two window photos and the checklist updated when they arrived: 34 seconds of model time and $0.0018 ([the loop, measured](docs/evaluation/coordinator.md#the-photo-request-loop-task-12c); `python -m tests.model.photo_loop` re-runs it).
> The adjuster's open claim shows each step as it happens, with whether a rule or an agent decided it and why. Live with the published agents, Lucia Ibarra's claim reached her photo request on screen in 15 to 31 seconds, and the updated checklist 12 to 13 seconds after her photos ([on screen, measured](docs/evaluation/coordinator.md#on-screen-as-it-happens-task-12b)).
> The adjuster's decision view shows what there is to decide and where its amount comes from, the checklist, each piece of evidence with its source, and the claim's history.
> The adjuster approves, changes the amount or sends back, one payment at a time, and nothing is approved or paid without that. The decision and its documents arrive in the claims system with a payment request. A home that can't be lived in gets the living-expense advance as its own decision, besides the repair.
> The insurer's claims system is a stand-in in Azure Cosmos DB, without keys, reached only through one connector. Its records are listed at `/claims-system`.
> The desk adjuster opens only the claims assigned to her, for 30 days, and every open and refusal is logged. To see a refusal, end the address with `#CS-2026-01001`, a case that isn't hers.
> A Results page shows adjuster minutes for today's path (132, assumed) and with ClaimSurge (33, projected), the minutes timed in the demo, model cost from the agents' log, an adjustable projection to 180,000 claims, the image test (60 of 60 readings matched in the latest runs, 59 of 60 in the ones before) and the adjuster's corrections, kept as test cases.
> The demo has safeguards: every button that changes something needs the header saying who is acting, three claims the same agents prepared earlier can be opened, labeled as such, if a live run is slow or fails, and the app stops its agents at $0.50 of model use a day ([screenshots](docs/screenshots/task-18/)).
> The adjuster can ask about the open claim and tell the agents what to get, from an assistant that answers from the claim's records with each fact's source and can't decide or pay. Of 30 made-up test questions it handled 29 as expected by conditions written beforehand, and 27 on a strict reading of every answer, after two sentences of its instructions were changed on seeing the first results ([both runs and every miss](docs/evaluation/assistant-questions.md); `python -m tests.model.ask_questions` re-runs them, under $0.01).
> The assistant now sits in its own card with starter questions, and the claim's history lists everything that happened on it, oldest first: what the rules, the agents, the policyholder and the adjuster did ([screenshots](docs/screenshots/task-16b/)).
> The adjuster's queue shows the backlog in four counts that filter it, the days left to pay or deny each claim under Florida law, and a batch of living-expense advances that pass every check, approved together as the adjuster's own decisions ([screenshots](docs/screenshots/task-22/)).
> One pattern is found across claims: a rule matches estimates from one contractor line by line, a fraud agent with no tools judges them, and an SIU review holds only the payments that rely on them. With a planted pattern, it flagged the four planted claims and no other in 3 of 3 runs ([results, not a blind test](docs/evaluation/fraud-benchmark.md); `python -m tests.model.score_fraud` re-runs it, about $0.03; [screenshots](docs/screenshots/task-23/)). Two of the four, CS-2026-00445 and 00447, are also caught on a single claim, by the roof rule below. The other two, 00446 and 00448, are caught only by comparing claims with each other.
> An upload that tries to give orders is marked suspicious on the checklist, with its words quoted. The planted letter and two differently worded ones were each marked in 3 of 3 runs, and a letter with no orders never was ([one claim's check](docs/evaluation/hidden-instructions.md); `python -m tests.model.hidden_instructions` re-runs it, about $0.002 a run).
> An estimate that charges for more than 15% more roof than the home has leaves "the amount is right" unsure, with both figures and no repair amount. No photo is asked for, since a photo can't settle a roof's size: a rule asks once for a corrected or second estimate ([screenshots](docs/screenshots/task-23b/)).
> A guided tour walks a visitor through the demo run in 14 steps, marking each done only when the app has its result ([words](docs/design/tour-script.md), [screenshots](docs/screenshots/task-24/); checked in a browser with scripted stand-ins for the agents).

<!-- Opening: link to the hosted demo and a short moving capture of the demo run. Added at tasks 19 and 20. -->

## The problem

A major hurricane brings a US insurer 180,000 claims in a week, against a normal month of 20,000. Contact, evidence, access and fraud checks all wait for the same scarce person: the adjuster.

<!-- Figure: the problem in numbers. To come. -->

## The idea

Agents run the process and adjusters own the decisions. A case is opened before the policyholder calls, agents collect the evidence, and an adjuster is brought in only when there is something to decide.

<!-- Diagram: today's process beside the new one. To come. -->

## What it does

**Cases are opened before anyone calls.** The supervisor loads the storm, and a case opens for every home in its path, with its policy details, and its before-and-after aerial pictures where they have arrived. Nothing is written to the insurer's claims system.

![A case opened from the storm, with made-up aerial pictures of the home before and after](docs/screenshots/task-14a/desktop-empty.jpg)

**The policyholder confirms on a phone.** Each home in the storm's path gets a message from an AI assistant that says why, names the responsible adjuster with a license number, links to the case and gives a number to reach a person. Confirming damage, with sample photos, files the claim in the insurer's claims system. "No damage" closes the case and writes nothing there. No real message is sent.

<img src="docs/screenshots/task-10/phone-policyholder-thread.png" width="300" alt="The policyholder's messages on a phone: the first message, their answer with two photos, and what happens next">

**Agents fetch what is missing.** A coordinator agent works each filed claim and chooses what to get: a photo from the policyholder, or a drone flight or site visit. When a requested photo arrives, the checklist updates without anyone asking. A visit or flight costs more than the agents may order, so it waits for the supervisor. It asks for nothing more while a message is unanswered, and each claim gets at most four specialist calls.

<img src="docs/screenshots/task-12c/phone-photos-asked.jpg" width="300" alt="Lucia Ibarra's phone: we need more photos, the two cracked windows, with sample photos to pick and a Send photos button">

**The work is visible as it happens.** The adjuster's open claim keeps a history, oldest first: who acted (a rule, an agent or a person), what they did and why. While the agents work, each step appears as they take it, and a pulsing row says what is happening now.

![A claim mid-run: the claim's history with the case opened, the policyholder's answer, the rules' and the coordinator's steps with their reasons, and the evidence agent reading the pictures, photo, statement and estimate](docs/screenshots/task-16b/desktop-mid-run.jpg)

**Claims are routed by urgency and evidence.** Each claim is labeled Destroyed, Unlivable or Standard, and its evidence Complete or Incomplete. The adjuster's queue puts the most urgent claims that are ready to decide first, the fewest days left first among claims as urgent, with what there is to decide. For the demo, the supervisor can play the other sample policyholders' answers, each marked as simulated, so the queue fills.

![The adjuster's queue: claims ready to decide, the most urgent first, each with its labels and amount](docs/screenshots/task-13/desktop-queue-top.png)

**The backlog and its deadlines at a glance.** Four counts above the list show what is ready to decide, waiting on the policyholder, sent back and decided, and selecting one filters the list. Each claim shows the days left to pay or deny it: 60 days from when the insurer received notice of the claim ([Florida Statutes 627.70131(7)(a)](https://m.flsenate.gov/statutes/627.70131)). The list can also be sorted by days left alone, whatever the urgency, and a claim in its last 10 days is marked. The demo doesn't model the extension of up to 30 days that regulators can order in a declared emergency, the statute's pauses of the clock during mediation or other dispute resolution and while a policyholder is late with requested information, or its excuse for a policyholder's fraud or lack of cooperation. Notice dates on simulated claims are made up to show how the deadline works; a policyholder's own answer counts from when they give it.

![Your claims: four counts, a batch to review, the days left on each claim, and the law they come from](docs/screenshots/task-22/desktop-queue.jpg)

**Small advances can be approved together.** Living-expense advances that follow the standard schedule exactly, up to $3,000, and pass every check form a batch; one of the checks is that no SIU review is open. The adjuster sees each with its checks, can open or remove any, and approves the rest; each is recorded as her own decision, with the checks it passed. Repairs and policy-limit payments are always decided one claim at a time.

![The batch opened: each advance with its checks, a Remove button, and one Approve button](docs/screenshots/task-22/desktop-batch.jpg)

**One pattern is found across claims.** When estimates from one contractor match line by line, ordinary code notices, and the fraud agent (on screen, the comparison agent) judges whether the facts give an ordinary explanation. If they don't, one SIU review opens: the repair payments that rely on those estimates are held, and a living-expense advance can still be approved. Each policyholder is asked for a second estimate, once, and the adjuster sees that a review is open, what is on hold and when it's due, never the investigator's notes. The investigator sees the linked claims side by side, takes notes, and clears the review or confirms a finding, which goes to the adjuster and the supervisor. The adjuster still decides. A review still open after 5 days is escalated to the supervisor.

In the demo's planted pattern, two of the four matching estimates are caught on a single claim: CS-2026-00445 and 00447 charge for more roof than their homes have, so no repair amount is recommended for them, review or not. The other two, 00446 and 00448, are caught only by comparing claims with each other.

![The SIU investigator's screen: four estimates from one contractor match line by line, for roofs of different sizes, with each roof beside the area charged, and Confirm the finding and Clear the review](docs/screenshots/task-23/desktop-investigator.jpg)

**The adjuster decides from a prepared package.** A claim opens on what there is to decide and where its amount comes from, then what must be true, each piece of evidence with a link to its source, and the claim's history. The adjuster approves, changes the amount with a reason, or sends it back. A home that can't be lived in gets its living-expense advance as a decision of its own, and no agent can approve, deny or pay.

![The decision view: a living-expense advance with Approve, Change amount and Send back, and its repair payment as a separate decision](docs/screenshots/task-14b/desktop-approve-1-action.jpg)

**The adjuster can ask about a claim.** Beside the decision, the assistant's card answers from the open claim's policy, checklist, evidence, messages and agents' log, with a link to each fact's source. Starter questions show where the claim stands. It can ask the policyholder for a photo, have the evidence read again or request a visit, each logged as an agent's decision at the adjuster's request. It can't approve, deny or pay, and won't look at other claims or the SIU investigator's notes.

<img src="docs/screenshots/task-16b/phone-assistant-and-history.jpg" width="300" alt="The assistant's card with a starter question, an answer with its source link, and the start of the claim history below it">

**The insurer keeps its own claims system.** Claims, decisions, their documents and payment requests are written to it through one connector, and appear on its own screen without anyone typing them in. It is a stand-in here.

![The claims system's list: an advance and a repair approved by the adjuster, with their documents and payment requests](docs/screenshots/task-14b/desktop-claims-system-records.jpg)

**Adjusters see only their claims, for a limited time.** The list holds only the adjuster's own claims. Opening any other, or one whose assignment has ended, is refused. Every open and refusal is logged with who and when. The demo's rules apply to the made-up person you choose to act as.

![A refused claim: CS-2026-01001 isn't assigned to Dana Whitfield, so it can't be opened](docs/screenshots/task-15/desktop-case-refused.png)

**A guided tour.** On a first visit, a side panel (a bottom sheet on a phone) offers to walk the demo run: what to do and what to notice at each step, how that differs from today, and one button to the role a step needs. A step is marked done only when the app has its result, and says what to do first when it can't be done yet. A **Guided tour** button in the top bar reopens it, and closing it changes nothing.

![The guided tour beside a claim: step 3 done, with what to notice and how it differs from today](docs/screenshots/task-24/desktop-03-ready-to-decide.jpg)

<!-- One line per capability, added as each task is merged, each with one screenshot. -->

## How it works

![The planned claim flow: a storm opens a case, the policyholder confirms on a phone, agents gather the evidence, and an adjuster decides](docs/diagrams/claim-flow.svg)

*The planned flow, not all built yet.*

<!-- Animated architecture diagram: claims moving through the agents and the Azure parts. To come. -->

The solution works on top of the insurer's existing claims system through one connector. It does not replace it.

## Results

<!-- Adjuster minutes, cost per claim, the projection to 180,000 claims, and the test scores. Added at task 29. -->

## Try it

**Opening the hosted demo:** the first load can take up to a minute while the app wakes up. After that it is fast.

<!-- The hosted link, then how to deploy your own. Added at task 19. -->

### Run it on your own machine

You need Windows, 64-bit [Python 3.12](https://www.python.org/downloads/) and [Node.js](https://nodejs.org/) 20.19, or 22.12 or later. In PowerShell, from the repository folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-local.ps1
```

Then open http://localhost:8000. This is local mode: there is no sign-in, and only your computer can reach it. The hosted copy refuses to start in local mode.

A local run keeps its made-up data in memory, so every screen works without Azure and nothing in Azure is read or written. Everything starts over when you stop it.

The one exception is the agents, which the policyholder's phone view, the supervisor's demo control and the adjuster's question box start. With Azure set up in this folder (`azd env refresh` and `azd auth login`), a local run connects to them: a claim costs about $0.001 to $0.002, and playing all the sample answers about $0.013, in about a minute and a half. Without Azure, nothing is sent to the agents and the control says they aren't connected.

The claims prepared earlier (`data\prepared-claims.json`) are the agents' real runs, made with `.venv\Scripts\python.exe scripts\prepare_claims.py` for about $0.0025. A fast check says when the file is out of date.

The checks, in one command. They call no model and cost nothing:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\check.ps1
```

After that, the browser walk-through checks the screens at desktop and phone size and saves screenshots in `test-results\screenshots`:

```powershell
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe -m pytest tests\browser
```

After `azd up`, `scripts\check-azure.ps1` checks the Azure setup. One of its checks reads the database from your computer: with the network security perimeter on, your computer must be listed by its public address (`azd env set CLAIMSURGE_ALLOWED_IP <address>`, then `azd provision`), and a computer whose address keeps changing can't be let in.

## Limits of this demo

The hosted copy runs on Azure's free web hosting plan, and its database is reached through a feature Microsoft still offers as a preview, with no service guarantee. Both are because the demo subscription enforces cost and security rules.

- **The first visit is slow.** After 20 quiet minutes the app goes to sleep. The next visitor waits about a minute before the sign-in page appears (58 seconds when measured). After that it answers at once. For the judging days, January 1 to 6, the keep-awake test below keeps it awake.
- **There are daily limits:** 60 minutes of processor time and 165 MB of data sent. Past either, every visit gets an error until midnight UTC ([quotas](https://learn.microsoft.com/azure/app-service/web-sites-monitor), [limits](https://learn.microsoft.com/azure/azure-resource-manager/management/azure-subscription-service-limits#azure-app-service-limits)).
- **Processor time is well inside the limit.** Waking the app takes about 25 seconds of it, showing a claim a fraction of a second, and a three-question conversation with the adjuster's assistant under a second ([measured](docs/evaluation/assistant-questions.md#one-conversation-on-the-free-plan)).
- **Data is the tighter limit.** A first view of the claims list sends about 195 KB, a later one about 11 KB, and leaving it open about 0.5 MB an hour. A first visit that opens one claim, with its pictures and photos, sends about 290 KB, on a phone or a desktop, and each further claim about 145 KB. Pictures already seen are not sent again. That is room for roughly 550 such first visits a day. The guided tour adds about 9 KB to a first visit. A policyholder's first visit, with its pictures and sample photos, sends about 600 KB on a sharp phone screen, room for about 270 a day.
- **Following the agents live costs little.** An open claim asks for new steps every second while the agents work and every 2 seconds otherwise, and not at all while its tab is hidden. Following one claim's run adds about 15 KB, in about 20 requests for new steps. A claim left open with nothing happening sends about 0.3 MB an hour, somewhat more on the hosted copy, which adds its own headers.
- **Model use is capped at $0.50 a day**, about 20 runs of the whole demo. An Azure budget only sends alerts, so the app keeps this limit itself: at it, the agents stop until midnight UTC and every screen says why. `CLAIMSURGE_DAILY_MODEL_LIMIT_USD` sets another limit.
- **The adjuster's assistant can be wrong.** For example, on test question 6, "Is the home livable according to the policyholder?" (CS-2026-00435), it answered that the records don't say, although the policyholder had answered that the home can't be lived in: it read only their statement, not their answer. Check what it says against the linked source. It handled 29 of the 30 test questions by their pass conditions and 27 on a strict reading ([every miss](docs/evaluation/assistant-questions.md)).

Deploying into a subscription without those rules: `azd env set APP_SERVICE_PLAN_SKU B1` gives a paid plan that stays awake, and the preview feature stays off unless you set `USE_NETWORK_SECURITY_PERIMETER` to `true`.

**Keeping a free app awake** is off unless you turn it on. `azd env set USE_KEEP_AWAKE_CHECK true` before `azd up` adds an Application Insights [availability test](https://learn.microsoft.com/azure/azure-monitor/app/availability) that visits the app every 5 minutes from one location, with the Log Analytics workspace that keeps its results. It expects the redirect to sign-in, so sign-in stays as it is, and it costs about $4.46 a month ($0.0005 a visit). In a test, visits every 5 minutes without signing in kept the app awake for 150 minutes, and used about 0.2 MB of the free plan's 165 MB a day and 5 of its 60 processor-minutes. To stop paying, set the switch back to `false` and delete the test, since setup never deletes anything: `az resource delete --resource-group rg-claimsurge --resource-type Microsoft.Insights/webtests --name <its name>`.

A production system would differ: see [the production architecture](docs/architecture/production.md).

## Known gaps

This is a demo. These are simulated or left for later:

- All data is made up, including the images, which are AI-generated. It does not prove accuracy on real storm damage.
- Only the 20 sample homes have pictures. The other 109 cases say "Aerial imagery not received yet".
- Two made-up policyholders, Marisol Vega and Lucia Ibarra, have a phone view. They pick from sample photos; uploading your own isn't built.
- The other sample policyholders' answers are played by a demo control on the supervisor's screen, and marked as simulated. One of them hasn't been reached, so nothing is played for that home. An agent's message to one of them is marked as not really sent and stays unanswered.
- The insurer's claims system, payments, the imagery source, drone flights and site visits are stand-ins. A drone flight or visit an agent asks for is recorded for the supervisor; the screen to answer it isn't built yet.
- Microsoft 365 controls (Entra access packages, Teams, DLP) are documented, not running.
- Only Florida's rules are modeled.
- No real text message or email is ever sent.
- One sign-in guards the hosted copy, for invited people; the tenant's Global Administrators can always get in. Real sign-in for each adjuster is a later phase.
- Sending a claim back records the adjuster's reason. The agents don't act on it yet. Claims can't be sent back in a batch.
- The check across claims is narrow: it compares estimates from one contractor, on this demo's claims only. A match (the same lines, each quantity and price within 5%) and the 5-day review are assumptions. In production the comparison would run across all open claims and earlier storms.
- A pattern only shows once a second matching claim arrives, and an approval made before that stands. The review shows it.
- A second estimate can be asked for, but not sent: the phone view takes photos only. An open review doesn't stop the count of days left to pay or deny.
- Days left follow only Florida's pay-or-deny deadline, not others such as the 7-day acknowledgment, and leave out what's listed above: the regulators' extension, the statute's pauses and its excuse for fraud or lack of cooperation.
- There is no deny button: version one approves, changes an amount or sends back.
- The adjuster's assistant can put a question to the policyholder, but in the demo they can reply only with photos, or by phone. The policyholder can't ask the assistant questions yet.
- The adjuster minutes on the Results page are assumed for both paths. The demo's own timing is someone deciding made-up claims, not a real review.

<!-- Add each new gap here as it is found. -->

## Further reading

- [Spec](spec.md)
- [Plan](plan.md)
- [Decisions](decisions.md)

<!-- Architecture, threat model, evaluation and white paper: to come. -->
