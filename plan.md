# Plan

Approved by Jose on December 23, 2026. The spec is in `spec.md`. Numbers like (6) are the spec's capabilities.

## How to start a task

Paste this as the first message of a new Copilot session, with the task number filled in:

> Use the spec-first-build skill. Read `.github/copilot-instructions.md`, then in `plan.md` the status table and the card for task N, then `decisions.md`. Read only the sections of `spec.md` that the card names. Build task N only, on its own branch. Run its checks and the earlier ones, show me the results, and stop for my approval before merging.

## The design

One web app does the work, and everything lives in one resource group, in West US 3.

| Part | Azure service | Microsoft Learn source |
| --- | --- | --- |
| Web app | App Service, running Python, on the free plan. B1 is a setup setting | https://learn.microsoft.com/azure/app-service/quickstart-python and https://learn.microsoft.com/azure/app-service/web-sites-monitor |
| Sign-in | App Service built-in authentication with Microsoft Entra, with "assignment required" | https://learn.microsoft.com/azure/app-service/configure-authentication-provider-aad and https://learn.microsoft.com/entra/identity-platform/howto-restrict-your-app-to-a-set-of-users |
| Agents | Microsoft Agent Framework for Python, with models in a Foundry project | https://learn.microsoft.com/agent-framework/integrations/by-component/model-providers/microsoft-foundry and https://learn.microsoft.com/agent-framework/integrations/by-component/agent-services/foundry |
| Agents as a team | Agents-as-tools: the coordinator calls each specialist as a tool | https://learn.microsoft.com/agent-framework/journey/agents-as-tools |
| Working store and stand-in claims system | Azure Cosmos DB, serverless, two separate databases, without keys. A network security perimeter (preview) where a policy closes public access | https://learn.microsoft.com/azure/cosmos-db/how-to-connect-role-based-access-control and https://learn.microsoft.com/azure/cosmos-db/how-to-configure-nsp |
| Image storage | The demo: the web app serves the pictures. Production: Azure Blob Storage (see `decisions.md`) | https://learn.microsoft.com/azure/developer/azure-developer-cli/service-packaging-ignore-files |
| Monitoring | Application Insights, plus a budget on the resource group | https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-acm-create-budgets |
| Setup script | Azure Developer CLI (`azd`) with Bicep | https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-up-workflow and https://learn.microsoft.com/azure/foundry/how-to/create-resource-template |
| Screens | React with Microsoft's Fluent components, restyled to `docs/design/design.md` | https://learn.microsoft.com/office/dev/add-ins/quickstarts/fluent-react-quickstart, and react.fluentui.dev for the parts (see decisions.md) |

These pages were found through Microsoft Learn on December 23, 2026 and read in excerpt. Re-read the page before using it. Names and steps in this area change often.

### Design decisions

- One web app holds the screens, the program and the agents.
- Python for the program, React for the screens. The built screens are served by the same web app.
- No keys anywhere. The web app uses its own Azure identity. Jose's own account gets the same access, for running locally.
- Two setup switches cover what subscriptions differ on: the web plan (free by default) and the network security perimeter around the database (off by default, on for the demo subscription).
- An agent can only do what its tools allow. Each tool is a small function in the app. No tool approves, denies or pays.
- The assistants answer by calling tools that read the claim's records. With nothing found, they say so.
- The connector is one module. Nothing else may read or write the claims system. An automated check enforces it.
- Two ways to run: locally without sign-in, and hosted with sign-in. The hosted copy refuses to start in local mode.
- Every agent step is written to the log as it happens, with its reason and its cost.

### Proposed folders

| Folder | Holds |
| --- | --- |
| `infra/` | The setup script (Bicep). `azure.yaml` sits at the repository root, so `azd up` runs from there |
| `app/` | The Python program: `api/`, `agents/`, `tools/`, `connector/`, `store/` |
| `web/` | The React screens |
| `data/` | The made-up data, each file labeled as made up |
| `tests/` | Checks. `tests/fast/` call no model. `tests/model/` call a model. `tests/browser/` drive a browser |
| `scripts/` | One-off scripts, including throwaway risk tests under `scripts/spikes/` |
| `docs/` | Design file, architecture, evaluation |

A task may adjust this if it records why in `decisions.md`.

## Three rules for quiet sessions

1. **A session starts from its card** and asks nothing the card answers.
2. **Azure parts are added when first needed**, starting from Microsoft's template. No task creates everything at once.
3. **Every merged task is deployed to the hosted copy**, from task 7 on.

## Status

Update this table at the end of every session. Status is one of: not started, in progress, waiting for approval, done, cut, closed (no session of its own, with what was left moved to another task).

| # | Task | Tier | By | Status |
| --- | --- | --- | --- | --- |
| 0 | Check script reviewed in Claude | Setup | Dec 24 | done |
| 1 | Confirm the setup inside Copilot | Setup | Dec 26 | done |
| 2 | Resource group, Foundry project, empty web app | Setup | Dec 26 | done |
| 3a | Prove one agent on images | Setup | Dec 26 | done |
| 3b | Prove the team of agents | Setup | Dec 26 | done |
| 4a | Prove sign-in | Setup | Dec 26 | done |
| 4b | Prove the made-up images | Setup | Dec 26 | closed, checks moved to task 6 |
| 5 | Set the look (in Claude) | Setup | Dec 26 | done |
| 6 | Made-up data (in Claude, except images) | Setup | Dec 26 | done |
| 7 | App skeleton | First | Dec 30 | done |
| 8 | Stand-in claims system and the connector | First | Dec 30 | done |
| 9 | Cases opened from the storm | First | Dec 30 | done |
| 10 | Policyholder phone view | First | Dec 30 | done |
| 11 | Checklist and the evidence agent | First | Dec 30 | done |
| 12a | Coordinator and the log | First | Dec 30 | done |
| 12b | Live progress on screen | First | Dec 30 | done |
| 12c | The photo request loop | First | Dec 30 | done |
| 12d | A home that can't be lived in, and adding to a claim | First | Dec 30 | done |
| 13 | Labels and the queue | First | Dec 30 | done |
| 14a | Decision view, read-only | First | Dec 30 | done |
| 14b | Decisions and write-back | First | Dec 30 | done |
| 15 | Access limited to assigned claims | First | Dec 30 | done |
| 16 | Adjuster assistant | First | Dec 30 | done |
| 16b | Assistant card and claim history | First | Dec 30 | done |
| 17 | Results view | First | Dec 30 | done |
| 18 | Demo safeguards | First | Dec 30 | done |
| 18b | Keep-awake test (switch off after Jan 6, in task 29) | Hosted | Jan 1 | done |
| 19 | Final check of the hosted copy | Hosted | Jan 1 | waiting for approval |
| 20 | Demo run by someone else | Hosted | Jan 1 | not started |
| 21 | Policyholder assistant answers open questions | Second | Jan 3 | not started |
| 22 | The adjuster's queue | Second | Jan 3 | done |
| 23 | Fraud flag and the SIU hold | Second | Jan 3 | done |
| 23b | An estimate can't charge more roof than the home has | Second | Jan 3 | done |
| 24 | Guided tour | Second | Jan 3 | done |
| 25 | Hidden instructions in an upload | Second | Jan 3 | done |
| 26 | Surge replay | Second | Jan 3 | not started |
| 27 | Clock, supervisor screen, separate copy per viewer | Second | Jan 3 | not started |
| 28 | Deploy from the README into a fresh subscription | Second | Jan 3 | done |
| 29 | Time the benchmark and finish the README | Finish | Jan 5 | in progress: README restructure waiting for approval; timing and final results not started |
| 30 | Video and rehearsal | Finish | Jan 5 | in progress: video waiting for approval; the two rehearsals not started |

A missed date removes second-tier tasks, last one first. It never moves a date.

## Task cards

Every card has the same parts. **Read** names the spec sections to open. **Not in this task** is what to leave alone.

### Task 0: Check script reviewed in Claude

- **Goal:** find setup problems before any Copilot session.
- **Do:** Jose runs `scripts/check-setup.ps1` in PowerShell and pastes the output into Claude.
- **Done when:** every tool is present, the terminal is signed in to the tenant and subscription named in `~/.copilot/claimsurge-azure.local.md`, and the policies and model quota have been read.

### Task 1: Confirm the setup inside Copilot

- **Goal:** prove Copilot sees what it needs.
- **Build:** nothing.
- **Done when:** Copilot lists the skills `spec-first-build`, `idea-discovery` and `frontend-design`, lists the Microsoft Learn server and fetches one page from it, reads the files named in the instructions, and says where things stand.
- **Not in this task:** any code.

### Task 2: Resource group, Foundry project, empty web app

- **Goal:** a setup script that works in this subscription, and the first proof of what its policies allow.
- **Read:** spec "Where it runs in Azure". Learn: the `azd up` workflow, the Python quickstart for App Service, Foundry by Bicep.
- **Build:** start from Microsoft's `azd` template for a Python web app on App Service. Add a Foundry resource, a project and one model deployment. Add a budget with an email alert on the resource group. Grant the web app's identity and Jose's account access to call the model.
- **Done when:** `azd up` runs clean into `rg-claimsurge`. A second run changes nothing. The empty web app answers. From Jose's machine and from the web app, a one-line call to the model succeeds without a key. Anything a policy blocked is listed in `decisions.md` with its fix.
- **Not in this task:** the database, storage, sign-in, any app code.

### Task 3a: Prove one agent on images

- **Goal:** know that an agent can judge damage from a pair of images, how fast, and with which model.
- **Read:** spec capability 3 and "Data". Learn: Agent Framework multimodal, Foundry model provider.
- **Build:** throwaway code in `scripts/spikes/`. One agent takes a before-and-after pair and returns a damage level, a confidence and a reason. Run it on a few pairs with two models.
- **Done when:** results, seconds per call and cost per call for both models are written to `docs/evaluation/model-choice.md`, and one model is chosen in `decisions.md`.
- **Not in this task:** anything that will be kept as app code.

### Task 3b: Prove the team of agents

- **Goal:** know that a coordinator calling specialists fits in the time limit, and choose where agents are defined.
- **Read:** spec capability 13. Learn: agents as tools, Foundry Agent Service with Agent Framework.
- **Build:** throwaway code. A coordinator calls two specialists as tools. Try it first with agents defined in Foundry, then with agents defined in the app using Foundry's models.
- **Done when:** the whole chain is timed for both routes against the 60-second limit, and the route is chosen in `decisions.md` with the reason. Prefer agents defined in Foundry if they meet the limit.
- **Not in this task:** app code.

### Task 4a: Prove sign-in

- **Goal:** only invited people can open the hosted page.
- **Read:** spec capability 11, "How the demo stands in for the real world". Learn: App Service Entra sign-in, restrict an app to a set of users, external collaboration settings.
- **Build:** add built-in sign-in to the web app through the setup script. Set "assignment required". Invite one outside account as a guest and assign it.
- **Done when:** the invited outside account gets in. An uninvited account is refused. The test uses a non-admin account, because a Global Administrator bypasses the assignment rule. If guest invitations are blocked, record it and switch to demo accounts created in Jose's tenant.
- **Not in this task:** roles inside the app.

### Task 4b: Prove the made-up images (closed)

Closed on December 25, 2026, without a separate session. Task 3a showed that editing the undamaged picture keeps the same home across damage levels. The remaining checks are in the image part of task 6.

### Task 5: Set the look (in Claude)

- **Goal:** one approved look before any screen is built.
- **Do:** in Claude, with Claude Design: a design system and the adjuster's decision view at finished quality. Jose approves.
- **Done when:** `docs/design/design.md` holds colors, type, spacing and the reusable parts, and reference screenshots of the decision view sit beside it.

### Task 6: Made-up data (in Claude, except images)

- **Goal:** all sample data in the repository before the app needs it.
- **Do:** in Claude: 200 policies in one Florida county, the storm path, 20 benchmark claims with expected urgency and evidence labels, contractor estimates with one planted fraud pattern, the price list, the standard advance schedule, the 30 test questions with expected handling, and the baseline assumptions with sources.
- **Done when:** the files are in `data/`, each labeled as made up, with a short `data/README.md` describing each file.
- **Image part, read:** spec "Data", "Why made-up images".
- **Image part, do:** make the pictures in `data/image-briefs.json` as task 3a decided: with `gpt-image-2.5-sunburst`, editing the undamaged picture. Make one home first and check it before making the rest.
- **Image part, done when** (checks moved from task 4b):
  - each home's ground and indoor photos look like the same home as its overhead view,
  - the model chosen in task 3a reads the planted damage level,
  - the way of making the pictures is written down.
- **Image part, if the same home can't be kept consistent:** choose a fallback in `decisions.md`: use fewer homes, or use illustrated homes and say so.

### Task 7: App skeleton

- **Goal:** an app that runs locally and hosted, with the approved look and the checks in place.
- **Read:** spec "How it is built", "Look and feel", capability 11 (role switching and reset only). `docs/design/design.md`.
- **Build:** the Python program serving the built React screens. A shell with the role switcher (policyholder, desk adjuster, supervisor, SIU investigator) that always shows the current role. A reset button. Local mode without sign-in, which the hosted copy refuses to start in. One command that runs the fast checks. The README's "Run it on your own machine". Confirm on GitHub that an animated diagram plays in the README.
- **Done when:** it runs on Jose's machine and on the hosted copy, the one command passes, and screenshots at desktop and phone size are attached.
- **Not in this task:** any real screen content, any agent.

### Task 8: Stand-in claims system and the connector

- **Goal:** the insurer's system, as a stand-in, reachable only one way.
- **Read:** spec capability 12, "Data" (last paragraph).
- **Build:** add Cosmos DB to the setup script, with two databases. The stand-in claims system holds policies, claims, decisions and payment requests. The connector is the only module that reads or writes it. A plain list screen shows its records. Load the policies from `data/`.
- **Done when:** policies can be read and a claim, a decision and a payment request written through the connector. A check fails if any other module touches the claims system. Both the web app and Jose's account work without a key.
- **Gap accepted by Jose:** his computer can't reach the database, so only the web app reads and writes it (see `decisions.md`).
- **Not in this task:** the working store's contents beyond what this needs.

### Task 9: Cases opened from the storm

- **Read:** spec capability 1.
- **Build:** loading the storm opens a case in the working store for every policy inside its path, with policy details and images attached.
- **Local runs:** keep their made-up data in memory, so every screen works on a computer the database's perimeter can't let in. The in-memory store and the real database pass the same checks, written once: the fast checks run them in memory, and `check-azure.ps1` runs them against the real database on the hosted copy. Update the README's line on local runs.
- **Done when:** both criteria of capability 1 pass. Nothing is written to the claims system. The same store checks pass in memory and on the hosted copy.
- **Not in this task:** messages to policyholders.

### Task 10: Policyholder phone view

- **Read:** spec capability 2, "How the demo stands in" (messages, photos).
- **Build:** a phone-sized view. The first message with its link, instructions, phone number, and the supervisor's name and license number. Confirm damage and pick sample photos. "No damage" closes the case.
- **Done when:** all five criteria of capability 2 pass. Confirming files a claim through the connector. "No damage" writes nothing to the claims system. No real message is sent.
- **Not in this task:** the assistant answering open questions (task 21).

### Task 11: Checklist and the evidence agent

- **Read:** spec capability 3, including where the amount comes from. Decisions on the model and the agent route.
- **Build:** the checklist with five conditions, each marked established, missing or unsure, with its evidence and source. The evidence agent reads images, photos and the estimate. The amount follows the three rules.
- **Rules in code:** each checklist condition that can be settled by a rule (policy in force and covers the cause, home inside the storm path, estimate lines against the price list, deductible arithmetic) is decided by ordinary code, and the agents handle only what needs judgment. The instructions must define what established, unsure and missing mean for each condition, and the answers are scored against the 20 benchmark claims.
- **Reading pictures:** the picture reader judges the dwelling only, and reports other structures (fences, sheds, screens) separately.
- **Wind or flood:** this question is settled by a rule from the policy and storm data, not from pictures.
- **Done when:** all criteria of capability 3 pass on the benchmark claims, and each run is logged with its cost.
- **Not in this task:** choosing what to fetch next (12a).

### Task 12a: Coordinator and the log

- **Read:** spec capabilities 4 and 13.
- **Build:** the coordinator reads the checklist, chooses the next step and calls a specialist as a tool. Every step is logged with what was asked, what came back, why, and the cost. Each agent has only the tools its job needs.
- **Done when:** the four criteria of capability 13 pass. Two claims with different needs produce different sequences. A check proves no agent has a tool that approves, denies or pays.
- **Not in this task:** any screen.

### Task 12b: Live progress on screen

- **Read:** spec capability 4 (the 60-second criterion), "Look and feel".
- **Build:** the claim's screen shows each agent step as it happens, with a designed "agent is working" state, and the log with reasons.
- **Done when:** one claim's agent work finishes within 60 seconds and each step appears as it happens. Screenshots attached.

### Task 12c: The photo request loop

- **Read:** spec capability 4.
- **Build:** an agent requests a missing photo from the policyholder. When it arrives, the checklist updates without anyone asking. Costly evidence above the limit is recorded as a request for the supervisor and waits. Drone flights and visits are simulated requests.
- **Done when:** criteria 1, 3 and 4 of capability 4 pass.
- **Not in this task:** the supervisor's screen (task 27).

### Task 12d: A home that can't be lived in, and adding to a claim

Jose's fix from his try-out on December 29: as Lucia Ibarra he said the home can't be lived in, her phone couldn't send the photo asked for, the claim read "Evidence complete", and then neither she nor the adjuster could say anything more.

- **Read:** spec capabilities 2 (the adjuster named, and adding a photo or note), 3, 4, 5, 6 (the advance with no photo, and the batch), 9 (a note) and 14 (saying why).
- **Build:** rules in ordinary code. No agent's instructions or published version change.
  - The rule's one follow-up for the photo of why the home can't be lived in, and on the phone that photo and "I don't have a photo of that".
  - "Add to your claim" on the phone: photos and a short note. A note is treated exactly like an upload, with a check on a note that tries to give orders.
  - The checklist lines, the evidence label and the queue counts.
  - The adjuster's requests outside the four-call limit, what a policyholder sends always read, and the assistant saying why it couldn't, with the number to call.
  - Messages about an assigned claim name its adjuster.
  - One new made-up photo, Lucia's bedroom ceiling (at most about $0.07, approved).
- **Screens:** the phone view, the claim's evidence label and the assistant's message, and, as Jose approved, the claims list's label, the decision card and the claim history. Task 24 is changing the screens in another session.
- **Done when:** the new criteria pass in the fast checks and in a browser walk of Jose's try-out, the earlier checks pass, the two approved live checks pass (a note that gives orders, and the try-out with the real agents, at most $0.03), and the benchmark's expected answers are unchanged (tell Jose before changing the key). Screenshots at phone and desktop size in `docs/screenshots/task-12d`. The README's demo steps still match the phone, and the write-ups say the change was made after a try-out. It merges before task 24.
- **Not in this task:** the supervisor's screen (task 27), the tour (task 24), uploading your own photos, deploying.

### Task 13: Labels and the queue

- **Read:** spec capability 5.
- **Build:** each claim carries an urgency label and an evidence label. The adjuster's queue puts the most urgent ready claims first.
- **Demo control (Jose, December 27):** the other 19 sample policyholders don't answer automatically. The supervisor's screen gets a control, labeled as a demo control, that plays their sample answers with their sample photos, so the queue fills. Each claim answered this way is marked as a simulated answer. Marisol is still answered by the viewer. In the sample data CS-2026-00433's policyholder hasn't been reached, so nothing is played for it.
- **Done when:** the criteria of capability 5 pass, and at least 18 of the 20 benchmark claims carry their expected labels, with every miss listed.

### Task 14a: Decision view, read-only

- **Read:** spec capability 6 (first criterion), `docs/design/design.md` and its reference screenshots.
- **Build:** the adjuster's decision view: the recommendation, the checklist, each piece of evidence with its source, the amount's source, and what the agents did.
- **Done when:** it matches the approved design, with loading, empty and error states. Screenshots attached.
- **Not in this task:** any action.

### Task 14b: Decisions and write-back

- **Read:** spec capability 6 (criteria 2 to 5) and capability 12.
- **Build:** approve, change the amount, or send back with a reason. The decision, the amount and the documents are written to the claims system through the connector, and the payment is requested there.
- **Done when:** the criteria pass, the records appear in the claims system's list, and a check proves no agent action can set approved, denied or paid.
- **Not in this task:** batch approval (task 22).

### Task 15: Access limited to assigned claims

- **Read:** spec capability 7, "How the demo stands in" (sign-in, time).
- **Build:** an adjuster can open only claims assigned to them, until the assignment's end time. Every open and every refusal is logged.
- **Done when:** the four criteria of capability 7 pass. Expiry is proven by an automated check.
- **Not in this task:** the on-screen clock (task 27).

### Task 16: Adjuster assistant

- **Read:** spec capability 14 (adjuster criteria), `data/` test questions.
- **Build:** a question box in the decision view. The assistant answers by calling tools that read the open claim's policy, checklist, evidence, messages and log, and shows the source of each fact. It can carry out a request within the agents' limits. It refuses to decide, and refuses questions about other claims or SIU notes.
- **Done when:** the adjuster criteria of capability 14 pass, and at least 27 of the 30 test questions are handled correctly, with every miss listed.
- **Not in this task:** the policyholder's open questions (task 21).

### Task 16b: Assistant card and claim history

Jose's change from his try-out on December 28: the assistant was hard to tell apart from the rest of the page, and "What the agents did" should read as the claim's history. No capability changes: the same information, shown differently.

- **Read:** spec capabilities 6, 13 and 14, `docs/design/design.md` ("The assistant's card" and "Claim history").
- **Build:** the whole assistant in one outlined card, with three starter questions; one claim history, oldest first, in place of "What the agents did" and the list of decisions.
- **Done when:** both match `design.md`, the history shows everything listed there, steps still appear as they happen (task 12b), nothing new is logged or decided, and the earlier checks pass. Screenshots of Lucia Ibarra's claim after her photos and a decision, and of a claim mid-run, at phone and desktop size, in `docs/screenshots/task-16b`. The data one claim visit sends is measured before and after.
- **Not in this task:** the Your claims screen (task 22's), apart from one change: once task 22 is merged and Jose says so, update from `main` and rename its "What the agents did" heading and sentence to match the claim history. Nothing else on that screen. Deploying.

### Task 17: Results view

- **Read:** spec capability 10, "Why these sizes", open points on the baseline.
- **Build:** adjuster minutes per claim, assumed step by step for today's path and for ClaimSurge's, with the minutes timed in the decision view shown beside them and never used in the projection. Model cost per claim from the log. The projection to 180,000 claims with every assumption listed and adjustable, its model cost from the production estimate. The image test results. Adjuster corrections stored as test cases.
- **Done when:** the criteria of capability 10 pass, except the surge replay (task 26).

### Task 18: Demo safeguards

- **Read:** spec capability 4 (last criterion) and capability 11 (daily limit).
- **Build:** claims prepared earlier by the same agents can be opened, labeled as prepared earlier. The app stops agents at its daily limit on model use and says why.
- **Monitoring:** an automatic check visits the hosted app every few minutes, well under 20, so it stays awake during the judging days, January 1 to 6. An Application Insights availability test is one way ([Learn](https://learn.microsoft.com/azure/app-service/web-sites-monitor)). Confirm that a visit without signing in counts, since sign-in sits in front of the app. Say what it costs in Azure before creating it.
- **Header on every change (from task 14b, after task 12c is merged):** Reset demo and Load storm must require the header, like every other action that changes something. The demo control's sample answers and the policyholder's answer don't require it today either, so they are included. A check proves that each one refuses a request without the header.
- **Done when:** the three pass, and the check's cost against the free plan's daily limits (60 processor-minutes, 165 MB sent) is measured.

### Task 19: Final check of the hosted copy

- **Read:** spec capability 11, "The demo run that defines done".
- **Build:** nothing new unless a check fails, apart from the browser test of the demo run on the hosted copy (`tests/hosted`). The hosted address is never written in the README or any committed file: it goes to judges by email, and the README says the link is sent with the invitation (Jose, December 29). The deploy steps are already there, written and tested in task 28. The invitation in `scripts\invite-user.ps1` gets its first real run here. Jose runs it for each judge himself.
- **Done when:** the browser test completes the demo run on the hosted copy, the budget alert is set, the repository scan finds no secrets, and the judges are invited and assigned.

### Task 20: Demo run by someone else

- **Do:** a person who didn't build it completes the demo run on the hosted copy without help.
- **Done when:** every stumble is listed, and each is fixed or logged as a gap. Screenshots and the moving capture are added to the README.

### Tasks 21 to 28: second tier, in this order

Each follows the spec's criteria for its capability.

- **21. Policyholder assistant answers open questions** (14). Same mechanism as task 16. It never states a decision.
- **22. The adjuster's queue** (5, 6), all on the Your claims screen. Don't edit the decision view (task 16 is changing it).
  1. Backlog at a glance: four counts above the list (ready to decide, waiting on the policyholder, sent back, decided). Selecting one filters the list.
  2. Days left: each claim shows the days left to pay or deny it under Florida Statutes 627.70131(7)(a). The queue goes by urgency, then by fewest days left, and can be sorted by days left alone. A claim in its last 10 days is marked, and the screen and the README say what isn't modeled.
  3. Batch approval: living-expense advances that follow the standard schedule exactly (at most $3,000) and pass every check. Each item shows its checks, and the adjuster can open or remove any item and approve the rest together. Each payment is that adjuster's own decision, written like a single approval. Repairs and policy-limit payments never enter a batch.
  - Done when: the new criteria of capability 5 and the batch criteria of capability 6 pass, task 14b's rules hold for a batch, and a check proves no agent action can approve.
  - Not in this task: batch send-back, charts, deadlines other than pay-or-deny.
- **23. Fraud flag and the SIU hold** (8). One planted pattern. The hold blocks only what relies on the held evidence. Built in one session with task 25 (Jose's choice, December 28), as Part A, with its own commits and results.
- **24. Guided tour** (11). A side panel that walks the demo run. Its words are `docs/design/tour-script.md`. Before its one deploy (Jose, December 29): update from `main` once task 12d is merged, recheck steps 5 to 9 against its new screens, tell Jose, then `azd deploy`, code only, by December 31.
- **25. Hidden instructions in an upload** (9). Built with task 23 as Part B, with its own commits and results.
- **26. Surge replay** (10). 200 simulated policies.
- **27. Clock, supervisor screen, separate copy per viewer** (4, 11).
- **28. Deploy from the README into a fresh subscription** (11).

### Task 23b: An estimate can't charge more roof than the home has

Jose's change from his review of task 23 on December 28: on CS-2026-00445, "The amount is right" read Established while the estimate charges for 2,800 sq ft of shingles on a 1,500 sq ft roof.

- **Read:** spec capability 3 (the roof-area criterion) and 4 (the estimate asked for by rule), `data/README.md`.
- **Build:** a rule in ordinary code, not an agent, as the criterion says, with a 15% margin. The policy record's panel shows the roof's size. No photo or flight is fetched for a roof charge: a rule asks the policyholder once for a corrected or second estimate, and an SIU review doesn't ask again. No new agent instructions or version. The answer key changes in `scripts/make_data.py`, the data is regenerated, and the checklist, label and fraud benchmarks are rerun, three runs each, with before and after in their write-ups. CS-2026-00446 takes 00445's place among the claims prepared earlier, and in the checks and screenshots that used 00445 as a claim with a repair payment. The README, the fraud write-up and `data/README.md` say that two of the four matching estimates are now caught on one claim by this rule, and the other two only by comparing claims.
- **Done when:** the new criteria pass, with the estimate asked alone and inside a review; the SIU review still opens on the four matching estimates, and the hold and the batch behave as before; the earlier checks pass; `decisions.md` and the write-ups say that the answer key was changed after seeing results, and why.
- **Not in this task:** screens beyond what the rule's text needs, setup files (tasks 24 and 28 are in other sessions), deploying.

### Task 29: Time the benchmark and finish the README

- **Do:** a person decides the 20 prepared claims while the app times them. Write the results, final pictures and every gap into the README. Someone new to the project reads it through.
- **README part (December 30, its own pull request):** the README leads with the problem, the hypothesis and the approach, with new diagrams and a retaken first-message picture; the build log moved to `docs/build-log.md`. Lines that claimed more than the code does were corrected, and its figures made to match the records. Still to do here: timing the benchmark, its results, the final pictures, and a read-through by someone new.
- **The keep-awake test (task 18b) is switched off and deleted after January 6:** `azd env set USE_KEEP_AWAKE_CHECK false`, delete the availability test, since setup never deletes (`az resource delete`, with Jose's approval), and remove its line from the local Azure notes file, so no later session creates it again. Left on, it costs $4.46 a month.

### Task 30: Video and rehearsal

- **Do:** one video session with HyperFrames. Rehearse the presentation twice, including the fallback to a claim prepared earlier.
- **Video (December 31 and January 1, one pull request):** 4 minutes 18 seconds, made from `tools/video`. Still to do here: put it where judges can watch it, link it from the README, and the two rehearsals.

## Work done in Claude alongside the build

| Work | When |
| --- | --- |
| The look, with Claude Design (task 5) | Before task 7 |
| The made-up data, except images (task 6) | Before task 9 |
| Baseline assumptions for today's process, with sources | Before task 17 |
| README diagrams: the problem, before and after, animated architecture | After the look is approved |
| Architecture documentation, threat model, other states | Dec 26 to 30 |
| White paper, deposited on Zenodo | By Jan 2 |
| Presentation | Draft Dec 31, final Jan 4 |
| Evaluation write-up | Jan 4 |

## Open risks

| Risk | How it shows up | What happens then |
| --- | --- | --- |
| A subscription policy blocks a part | The check script, or task 2 | Use the allowed setting the error names, or the nearest allowed service, and record it |
| Jose's account lacks access when running locally | "Forbidden" on his machine while the hosted copy works | The setup script grants Jose's account the same access as the app |
| No model quota in West US 3 | The check script, or task 2 | Request quota, or use the nearest region that has it |
| The agent chain is slower than 60 seconds | Task 3b | A faster model for specialists, specialists side by side, or agents defined in the app |
| Made-up images don't show the same home | Task 6, images | Edit the undamaged image, use fewer homes, or use illustrated homes and say so |
| Guest sign-in is blocked | Task 4a | Demo accounts created in Jose's tenant |
| Agents answer differently between runs | Checks that sometimes fail | Thresholds, not exact matches, and the misses are listed |
| Review time | Pull requests queue up | Review at fixed times each day. Keep tasks small enough to try in ten minutes |
