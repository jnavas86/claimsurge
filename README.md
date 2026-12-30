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
> Changed after a try-out: when a home can't be lived in and no picture shows why, a rule asks once for just that photo, "I have none" leaves the advance to the adjuster to decide after a call, and a policyholder can add a photo or a short note to a claim at any time ([screenshots](docs/screenshots/task-12d/); `python -m tests.model.photo_loop --unlivable` walks it with the real agents, about $0.005).
> [The deploy steps](#deploy-your-own-copy) set up a second copy from a fresh download, which ran the demo and was then removed. An administrator ran them, not a stranger.
> A guided tour walks a visitor through the demo run in 14 steps, marking each done only when the app has its result ([words](docs/design/tour-script.md), [screenshots](docs/screenshots/task-24/); checked in a browser with scripted stand-ins for the agents).
> The hosted copy passed the demo run in a browser test with the real agents, its budget alert is set and a secret scan of every commit is clean (`tests\hosted`). A tester was refused before being invited. Once invited, they were still stopped, by a sign-in rule of the tenant: see [who can get in](#limits-of-this-demo). After one last deploy, the run passed again, signed in with a work account that was invited as a guest.

<!-- Opening: a short moving capture of the demo run. Added at task 20. The hosted demo's address is sent with the invitation and never written here. -->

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

**Agents fetch what is missing.** A coordinator agent works each filed claim and chooses what to get: a photo from the policyholder, or a drone flight or site visit. When a requested photo arrives, the checklist updates without anyone asking. A visit or flight costs more than the agents may order, so it waits for the supervisor. It asks for nothing more while a message is unanswered, and on their own the agents use at most four specialist calls on a claim; what the adjuster asks for doesn't count.

<img src="docs/screenshots/task-12c/phone-photos-asked.jpg" width="300" alt="Lucia Ibarra's phone: we need more photos, the two cracked windows, with sample photos to pick and a Send photos button">

**A home that can't be lived in gets a way to show why.** When no picture shows why, a rule asks once for just that photo, the claim says its evidence is incomplete and that the advance waits on the policyholder, and the repair goes ahead. They can send the photo, or say they have none: then nothing is refused, and the advance goes to the adjuster to decide after calling them. After filing, they can add a photo or a short note at any time; a note is read exactly like an uploaded file, as evidence and never as an instruction. This came out of a try-out of the demo.

<img src="docs/screenshots/task-12d/phone-02-follow-up.jpg" width="300" alt="Lucia Ibarra's phone: a request for one photo that shows why she can't live in her home, the bedroom ceiling to pick, a note field, a Send photos button and a button to say she has no such photo">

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

**A guided tour.** On a first visit, a side panel (a bottom sheet on a phone) offers to walk the demo run: what to do and what to notice at each step, how that differs from today, and one button to the role a step needs. What the step points at is ringed in blue while the rest of the page dims, and every click still goes through. A step is marked done only when the app has its result, and says what to do first when it can't be done yet. A **Guided tour** button in the top bar reopens it, and closing it changes nothing.

![The guided tour beside a claim: step 3 done, with the decision it points at highlighted, what to notice and how it differs from today](docs/screenshots/task-24/desktop-03-ready-to-decide.jpg)

<!-- One line per capability, added as each task is merged, each with one screenshot. -->

## How it works

![The planned claim flow: a storm opens a case, the policyholder confirms on a phone, agents gather the evidence, and an adjuster decides](docs/diagrams/claim-flow.svg)

*The planned flow, not all built yet.*

<!-- Animated architecture diagram: claims moving through the agents and the Azure parts. To come. -->

The solution works on top of the insurer's existing claims system through one connector. It does not replace it.

## Results

<!-- Adjuster minutes, cost per claim, the projection to 180,000 claims, and the test scores. Added at task 29. -->

## Try it

**Opening the hosted demo:** you need an invitation, and a work or school Microsoft account whose own organization handles the second sign-in step ([why](#limits-of-this-demo)). The builder sends you the link, since Microsoft's invitation email may not arrive. If you can't get in, use the demo video (to come) or [deploy your own copy](#deploy-your-own-copy). The first load can take up to a minute while the app wakes up. After that it is fast.

### Deploy your own copy

This puts your own copy in your Azure subscription: a web app, a model, a database and sign-in. It shares nothing with the hosted demo.

**What was tested.** On December 28 and 29, 2026, a second copy was set up from these steps and a fresh download, ran the demo and was removed again. The app's builder did it with GitHub Copilot, as an administrator of the tenant and the subscription, in West US 3, on a Microsoft-managed subscription whose policy closes the database, from a Windows computer that already had the tools and was signed in. So the steps work for an administrator on that kind of subscription. **No stranger has followed them.** Not tested: an account without those roles, a subscription that leaves the database open, installing the tools, the image model, the invitation email, and letting your own computer into the database. The fixes under [Other problems](#other-problems) weren't needed.

**What you need**

- **A paid or enterprise Azure subscription.** A free trial, Azure for Students, Visual Studio monthly credits or Azure Pass can't run it, because they get [no quota](https://learn.microsoft.com/azure/foundry/openai/quotas-limits) for the model, `gpt-6-luna`.
- **The Owner role on that subscription.** Setup creates a resource group and gives permissions inside it.
- **Cloud Application Administrator or higher in the subscription's Microsoft Entra tenant.** Setup registers the sign-in app and [approves it for everyone](https://learn.microsoft.com/entra/identity/enterprise-apps/grant-admin-consent). In a tenant you made yourself, you are the Global Administrator, which is enough.
- **A Windows computer** with these tools. Each line installs one; then close PowerShell and open it again.

```powershell
winget install --id Git.Git
winget install --id Microsoft.PowerShell   # PowerShell 7. Setup needs it, and Windows comes with an older one
winget install --id Microsoft.Azd          # Azure Developer CLI
winget install --id Microsoft.AzureCLI
winget install --id Python.Python.3.12
winget install --id OpenJS.NodeJS.LTS
```

**Set it up**

1. Get the code and sign in. The two Azure tools keep separate sign-ins, so sign in to both, with the same account. The Azure portal shows your tenant ID and subscription ID.

   ```powershell
   git clone https://github.com/jnavas86/claimsurge.git
   cd claimsurge
   azd auth login --tenant-id <tenant-id>
   az login --tenant <tenant-id>
   az account set --subscription <subscription-id>
   ```

2. Name your copy and choose the region. Use `westus3` (West US 3): it is the only region this was tested in. For a second copy in the same subscription, give it another name here and set `CLAIMSURGE_RESOURCE_GROUP` (see [settings](#settings)).

   ```powershell
   azd env new claimsurge --subscription <subscription-id> --location westus3
   ```

3. Change any [settings](#settings) you need, then set everything up:

   ```powershell
   azd up
   ```

   It asks for `budgetAlertEmail`, the address that gets cost warnings. The budget is $50 a month on your copy's resource group. It sends email at 50% and 80% spent and when the forecast passes 100%. **It warns and doesn't stop spending.** The address stays on your computer, in `.azure\`, which is never committed.

   On a first run you may see "Waiting for permission to use Foundry to arrive". That is normal: [new permissions can take 10 minutes](https://learn.microsoft.com/azure/role-based-access-control/troubleshooting#azure-role-assignments) to apply. `azd` may also warn that it couldn't verify your permission to give roles, or that it saw no deployment status change. Both appeared in testing, and the setup had worked.

4. Check the setup, then open the app. The check makes three small model calls (about $0.001).

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\check-azure.ps1
   azd env get-value WEB_APP_URL
   ```

   Open that address and sign in with the same account. If the database checks fail, see [the fix below](#if-your-subscription-closes-the-database).

#### Settings

Set one with `azd env set <setting> <value>`, before `azd up`, or later followed by `azd provision`.

| Setting | What it does | Default |
| --- | --- | --- |
| `APP_SERVICE_PLAN_SKU` | `B1` is a paid plan that stays awake, about $12.40 a month. `F1` is free, sleeps after 20 quiet minutes and has [daily limits](#limits-of-this-demo) | `F1` |
| `USE_NETWORK_SECURITY_PERIMETER` | `true` when a policy [closes the database](#if-your-subscription-closes-the-database) | `false` |
| `USE_KEEP_AWAKE_CHECK` | `true` [keeps a free app awake](#limits-of-this-demo), about $4.46 a month | `false` |
| `CLAIMSURGE_MODEL_CAPACITY` | The model's rate limit, in thousands of tokens a minute, when your quota is lower | `150` |
| `CLAIMSURGE_RESOURCE_GROUP` | The resource group's name. Choose it before the first `azd up` | `rg-claimsurge` |
| `USE_IMAGE_MODEL` | `true` adds the image model that made the pictures. The app never calls it | `false` |

#### If your subscription closes the database

Some subscriptions have a policy that switches a database's public network access off. The app then can't reach its data, and `check-azure.ps1` fails its database checks and "The app runs on the web app". This shows whether that happened (`Disabled` means it did):

```powershell
az cosmosdb list --resource-group (azd env get-value AZURE_RESOURCE_GROUP) --query "[0].publicNetworkAccess" --output tsv
```

The fix puts the database in a [network security perimeter](https://learn.microsoft.com/azure/cosmos-db/how-to-configure-nsp), a preview feature. It took about 10 minutes in testing. Run these, then press **Reset demo** in the app, which loads the sample policies:

```powershell
azd env set USE_NETWORK_SECURITY_PERIMETER true
azd provision
```

Your own computer is then shut out of the database, so the "from this computer" database check keeps failing. To let it in, add your computer's public address: `azd env set CLAIMSURGE_ALLOWED_IP <address>`, then `azd provision`.

#### Other problems

| You see | Do this |
| --- | --- |
| A quota error for the model | Lower `CLAIMSURGE_MODEL_CAPACITY`. `az cognitiveservices usage list --location westus3 --output table` shows what is used |
| A quota error for the web app's plan | Set `APP_SERVICE_PLAN_SKU` to `B1`, or choose another region |
| A permissions error while creating the sign-in app | You need the Entra role above |
| An error about a deleted AI resource, after removing an earlier copy | Purge it (see [Remove it](#remove-it)) |
| "Another object with the same value for property uniqueName already exists" | [Delete the old app registration permanently](#remove-it) |
| The agents fail in the first minutes after setup | Wait 10 minutes and try again |

#### Run the demo

Everything is made up. The button at the top right shows who you are acting as; switch there.

1. As **Renee Okafor**, the supervisor, press **Load the storm**. A case opens for each home in its path. **Play the sample answers** then fills the adjuster's queue, marked as simulated (about a minute and a half, about $0.01).
2. As **Lucia Ibarra**, a policyholder, read the message, say the home is damaged, answer whether you can live there, add a photo and press **File my claim**. The agents start. When they ask for more photos, send them. If you said you can't live there, the phone also offers a photo that shows why, or lets you say you have none. After that, you can add a photo or a short note at any time.
3. As **Dana Whitfield**, the desk adjuster, open her claim. Look at the checklist, the evidence and the claim history, ask the assistant a question, then approve.
4. Follow **Open the claims system** to see the claim, the decision and the payment request.
5. End the address with `#CS-2026-01001`, a claim that isn't Dana's: it is refused, and logged.
6. Open **Results** for adjuster minutes, cost per claim and the projection.

**Reset demo** starts over.

#### How your copy differs from the hosted demo

- **Only you can sign in** until you invite someone: `powershell -ExecutionPolicy Bypass -File .\scripts\invite-user.ps1 -Email someone@example.com`. Microsoft emails them an invitation, which may land in junk mail or not arrive, so send them your copy's address too: a [direct link](https://learn.microsoft.com/entra/external-id/redemption-experience) works the same way. Your tenant's Global Administrators can always get in. A personal account that isn't in your tenant can't. An invited guest also has to pass your tenant's own sign-in rules; ours [stop personal email accounts](#limits-of-this-demo).
- **No network perimeter and no keep-awake test** unless you turn them on. On the free plan, the first visit after 20 quiet minutes takes about a minute.
- **No image model.** The pictures are already in the repository.
- **Your own database and agents,** with the same made-up data. The agents' wording, and now and then a reading, differs from run to run.

#### Time and cost

In testing, `azd up` took 14 and a half minutes, the database fix 10 minutes more, and removing the copy 19 minutes. Installing the tools comes on top.

At the default settings no part has a monthly fee: the web app is free, and the database and the model are paid by use. A whole demo run costs a few cents of model use, and the app stops its agents at $0.50 a day. The B1 plan and the keep-awake test cost what the table says.

#### Remove it

Run these from the folder you set it up in.

```powershell
# Note these first: removing the copy forgets them.
$appId = azd env get-value SIGN_IN_CLIENT_ID
$group = azd env get-value AZURE_RESOURCE_GROUP
$ai = azd env get-value FOUNDRY_ACCOUNT_NAME

# 1. Delete the resource group. It asks you to confirm first.
azd down --purge

# 2. The sign-in app is registered in Microsoft Entra, outside the resource group.
#    Delete it, then delete it permanently, or a later setup fails on its name.
az ad app delete --id $appId
$old = az rest --method get --url "https://graph.microsoft.com/v1.0/directory/deletedItems/microsoft.graph.application?`$filter=appId eq '$appId'" --query "value[0].id" --output tsv
az rest --method delete --url "https://graph.microsoft.com/v1.0/directory/deletedItems/$old"

# 3. Azure keeps a deleted AI resource, and its model quota, for 48 hours unless it is purged.
#    azd down --purge purges it, so yours shouldn't be listed.
az cognitiveservices account list-deleted --query "[].name" --output tsv
```

If step 3 lists your AI resource, purge it: `az cognitiveservices account purge --location westus3 --resource-group $group --name $ai`.

People you invited stay in your tenant; delete them in Microsoft Entra if you don't need them. Azure keeps a record of each setup run under the subscription's **Deployments**, at no cost. Entra also keeps the deleted copy's enterprise app and identities in its recycle bin, and [removes them after 30 days](https://learn.microsoft.com/entra/identity/enterprise-apps/delete-recover-faq); they don't block a new setup.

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

To walk the whole demo run on a hosted copy with the real agents, run this from the folder that has its `azd` settings. A window opens on Microsoft sign-in: sign in there. It takes about 5 minutes and a few cents of model use, and **it erases that copy's demo data**.

```powershell
$env:CLAIMSURGE_HOSTED_URL = azd env get-value WEB_APP_URL
.venv\Scripts\python.exe -m pytest tests\hosted -s
```

## Limits of this demo

The hosted copy runs on Azure's free web hosting plan, and its database is reached through a feature Microsoft still offers as a preview, with no service guarantee. Both are because the demo subscription enforces cost and security rules.

- **Not everyone invited can get in.** The demo's tenant requires a second sign-in step, and a guest can only set one up in it from certain Microsoft networks. So the hosted copy works for a work or school Microsoft account whose own organization handles that step, which [this tenant accepts](https://learn.microsoft.com/entra/external-id/authentication-conditional-access). A personal email account, such as Gmail or Outlook.com, is stopped, unless its second step was set up from one of those networks. Anyone who can't get in can use the demo video (to come) or [deploy their own copy](#deploy-your-own-copy). Microsoft's invitation email may not arrive, so the builder sends the link.
- **The first visit is slow.** After 20 quiet minutes the app goes to sleep. The next visitor waits about a minute before the sign-in page appears (58 seconds when measured). After that it answers at once. For the judging days, January 1 to 6, the keep-awake test below keeps it awake: on the night of December 28 the app stayed awake all night, about 9 hours of it with the test as its only visitor.
- **There are daily limits:** 60 minutes of processor time and 165 MB of data sent. Past either, every visit gets an error until midnight UTC ([quotas](https://learn.microsoft.com/azure/app-service/web-sites-monitor), [limits](https://learn.microsoft.com/azure/azure-resource-manager/management/azure-subscription-service-limits#azure-app-service-limits)).
- **Processor time is well inside the limit.** Waking the app takes about 25 seconds of it, showing a claim a fraction of a second, and a three-question conversation with the adjuster's assistant under a second ([measured](docs/evaluation/assistant-questions.md#one-conversation-on-the-free-plan)).
- **Data is the tighter limit.** A first view of the claims list sends about 195 KB, a later one about 11 KB, and leaving it open about 0.5 MB an hour. A first visit that opens one claim, with its pictures and photos, sends about 290 KB, on a phone or a desktop, and each further claim about 145 KB. Pictures already seen are not sent again. That is room for roughly 550 such first visits a day. The guided tour adds about 11 KB to a first visit. A policyholder's first visit, with its pictures and sample photos, sends about 600 KB on a sharp phone screen, room for about 270 a day.
- **A daily download may take about half of the data.** Once a day something signed in with access to the web app downloads the app's folder through its admin site. Azure's graph showed 77 MB for it on December 28 and 29. It isn't part of this project; it is probably a check the subscription runs, but that isn't confirmed. Azure's [metrics](https://learn.microsoft.com/azure/app-service/web-sites-monitor#metrics) include admin-site requests, but Microsoft Learn doesn't say whether they count toward the 165 MB. If they do, there is room for about 300 first visits a day that open a claim instead of 550, and about 145 policyholder first visits instead of 270.
- **Following the agents live costs little.** An open claim asks for new steps every second while the agents work and every 2 seconds otherwise, and not at all while its tab is hidden. Following one claim's run adds about 15 KB, in about 20 requests for new steps. A claim left open with nothing happening sends about 0.3 MB an hour, somewhat more on the hosted copy, which adds its own headers.
- **Model use is capped at $0.50 a day**, about 20 runs of the whole demo. An Azure budget only sends alerts, so the app keeps this limit itself: at it, the agents stop until midnight UTC and every screen says why. `CLAIMSURGE_DAILY_MODEL_LIMIT_USD` sets another limit.
- **The adjuster's assistant can be wrong.** For example, on test question 6, "Is the home livable according to the policyholder?" (CS-2026-00435), it answered that the records don't say, although the policyholder had answered that the home can't be lived in: it read only their statement, not their answer. Check what it says against the linked source. It handled 29 of the 30 test questions by their pass conditions and 27 on a strict reading ([every miss](docs/evaluation/assistant-questions.md)). On December 30, 3 of 10 answers to "Why this amount?" on CS-2026-00440 said the windows weren't within the price list, although they are. The record it reads put the list's high for one window beside the total for two. It now gives the high per unit, and 20 answers then got it right ([both runs](docs/evaluation/assistant-questions.md#run-again-after-the-estimate-lines-were-reworded-december-30)); the hosted copy has that wording since December 30. Asked "What does the aerial comparison show?", it often says the records don't say, although they do; a fix to the record answered it right 15 times out of 15, but the 30 test questions then scored lower, so it wasn't kept. In that run, asked only whether a contractor was licensed, it also messaged the policyholder for the license number, which nobody had asked for ([the attempt](docs/evaluation/assistant-questions.md#one-attempt-at-the-aerial-answer-not-kept-december-30)). Amounts are worked out by rules, not by a model, so a wrong sentence never changes one.

A copy you deploy gets the same free plan and limits unless you choose B1, and no preview feature unless you turn it on ([settings](#settings)).

**Keeping a free app awake** is off unless you turn it on. `azd env set USE_KEEP_AWAKE_CHECK true` before `azd up` adds an Application Insights [availability test](https://learn.microsoft.com/azure/azure-monitor/app/availability) that visits the app every 5 minutes from one location, with the Log Analytics workspace that keeps its results. It expects the redirect to sign-in, so sign-in stays as it is, and it costs about $4.46 a month ($0.0005 a visit). In a test, visits every 5 minutes without signing in kept the app awake for 150 minutes, and used about 0.2 MB of the free plan's 165 MB a day and 5 of its 60 processor-minutes. To stop paying, set the switch back to `false` and delete the test, since setup never deletes anything: `az resource delete --resource-group rg-claimsurge --resource-type Microsoft.Insights/webtests --name <its name>`. This prints its name: `az resource list --resource-group rg-claimsurge --resource-type Microsoft.Insights/webtests --query "[].name" --output tsv`.

A production system would differ: see [the production architecture](docs/architecture/production.md).

## Known gaps

This is a demo. These are simulated or left for later:

- All data is made up, including the images, which are AI-generated. It does not prove accuracy on real storm damage.
- Only the 20 sample homes have pictures. The other 109 cases say "Aerial imagery not received yet".
- Two made-up policyholders, Marisol Vega and Lucia Ibarra, have a phone view. They pick from sample photos and can type a short note; uploading your own photos or documents isn't built.
- The other sample policyholders' answers are played by a demo control on the supervisor's screen, and marked as simulated. One of them hasn't been reached, so nothing is played for that home. An agent's message to one of them is marked as not really sent and stays unanswered.
- The insurer's claims system, payments, the imagery source, drone flights and site visits are stand-ins. A drone flight or visit an agent asks for is recorded for the supervisor; the screen to answer it isn't built yet.
- Microsoft 365 controls (Entra access packages, Teams, DLP) are documented, not running.
- Only Florida's rules are modeled.
- No real text message or email is ever sent.
- One sign-in guards the hosted copy, for invited people with work or school accounts ([who can get in](#limits-of-this-demo)); the tenant's Global Administrators can always get in. Real sign-in for each adjuster is a later phase.
- Sending a claim back records the adjuster's reason. The agents don't act on it yet. Claims can't be sent back in a batch.
- The check across claims is narrow: it compares estimates from one contractor, on this demo's claims only. A match (the same lines, each quantity and price within 5%) and the 5-day review are assumptions. In production the comparison would run across all open claims and earlier storms.
- A pattern only shows once a second matching claim arrives, and an approval made before that stands. The review shows it.
- A second estimate can be asked for, but not sent: the phone view takes photos and short notes, not documents. An open review doesn't stop the count of days left to pay or deny.
- Days left follow only Florida's pay-or-deny deadline, not others such as the 7-day acknowledgment, and leave out what's listed above: the regulators' extension, the statute's pauses and its excuse for fraud or lack of cooperation.
- There is no deny button: version one approves, changes an amount or sends back.
- The adjuster's assistant can put a question to the policyholder, but in the demo they can reply only with a photo or a short note, or by phone. The policyholder can't ask the assistant questions yet.
- A note that tries to give orders is marked on the checklist and, like an uploaded letter that does, holds that claim's payments until a person has looked. There's no button to clear it.
- The adjuster minutes on the Results page are assumed for both paths. The demo's own timing is someone deciding made-up claims, not a real review.
- No stranger has deployed this from the README. Its builder did, as an administrator, on one kind of subscription ([what was tested](#deploy-your-own-copy)). The guest invitation in `scripts\invite-user.ps1` has been run once for real: it created and assigned the guest, but Microsoft's email reached neither their inbox nor their junk folder, and the tenant's sign-in rules then stopped them, as they used a personal email account.

<!-- Add each new gap here as it is found. -->

## Further reading

- [Spec](spec.md)
- [Plan](plan.md)
- [Decisions](decisions.md)

<!-- Architecture, threat model, evaluation and white paper: to come. -->
