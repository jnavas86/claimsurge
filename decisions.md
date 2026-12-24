# Decisions

Each decision with its date and reason. Add new ones at the bottom as they happen.

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-23 | Build approach C, evidence-driven claims: agents gather evidence and move each claim forward, and an adjuster decides | Chosen over contact-at-filing and an adjuster copilot, after pressure-testing the root causes |
| 2026-12-23 | Agents never approve, deny, reduce or pay. An adjuster approves every decision, including each advance | Case rule, and Jose's explicit choice |
| 2026-12-23 | The primary user is the surge desk adjuster | Their time is the scarce resource |
| 2026-12-23 | The solution works on top of the insurer's claims system through one connector, and never replaces it | An insurer should not need a migration to benefit |
| 2026-12-23 | Florida is the only state modeled | Most public data. The README lists what changes for other states |
| 2026-12-23 | First contact means a claim-specific message with a route to a person. Responses are reported separately | Meets Florida's acknowledgment content, section 627.70131, and does not depend on the policyholder |
| 2026-12-23 | Messages sent before a claim is assigned name the catastrophe desk supervisor as the responsible licensed adjuster | Florida requires the adjuster's name and license number on claim communications. A lawyer must confirm before production |
| 2026-12-23 | Made-up images replace the xBD image set | xBD is licensed CC BY-NC-SA 4.0, so it stays out of a public repository |
| 2026-12-23 | Sizes: about 200 policies, 20 benchmark claims, 30 test questions | Variety, not volume. A projection covers 180,000 claims |
| 2026-12-23 | Payments up to a made-up $2,500 that pass every check can be approved in a batch, by a person | Fast for small standard payments, and still a human decision |
| 2026-12-23 | Each claim carries two labels: urgency (Destroyed, Unlivable, Standard) and evidence (Complete, Incomplete) | An unlivable home can get its advance while its repair claim is incomplete |
| 2026-12-23 | The amount comes from the policy limit (destroyed), a standard schedule (unlivable), or the submitted estimate checked against a price list (everything else) | Every recommended amount needs a stated source |
| 2026-12-23 | The fairness check on routing moves to a later phase | Time. It is described in the documentation |
| 2026-12-23 | Copilot Studio is not used. Teams and Microsoft 365 are described in the documentation and not built | The agents are built on Foundry |
| 2026-12-23 | Ponytail is not used | The "fewest moving parts" rule and the spec-first-build skill cover it |
| 2026-12-23 | No code from the earlier submission is reused. Its resource groups are never touched | A clean start |
| 2026-12-23 | Judges test three ways: a hosted copy behind sign-in, deploying from the repository, and the video | The hosted copy is the main way in |
| 2026-12-23 | The white paper is deposited on Zenodo | Meets the minimum bar for a publication path. Mentor to confirm it counts |
| 2026-12-23 | Design: one web app on Azure App Service (Python and React), Microsoft Agent Framework with models in a Foundry project, Azure Cosmos DB, Blob Storage, Application Insights, and the Azure Developer CLI with Bicep | Fewest moving parts. Each choice is tied to a Microsoft Learn page in plan.md |
| 2026-12-23 | No keys anywhere. The app and Jose's account use their Azure identities | Nothing secret can reach a public repository |
| 2026-12-23 | Second tier holds: policyholder open questions, batch approval, fraud flag, tour, hidden-instruction test, surge replay, clock, supervisor screen, separate copy per viewer, deploy from README | None is on the path a judge follows |
| 2026-12-23 | The tenant, subscription and existing resource group names live in `~/.copilot/claimsurge-azure.local.md`, a file in Jose's user folder, outside the repository | The repository is public, and each Copilot session works in its own copy of the repository, which would not contain an ignored file |
| 2026-12-23 | The repository's `spec.md` and `plan.md` are the master copies from now on | One place to change, so sessions never read a stale copy |
| 2026-12-23 | Jose builds in the GitHub Copilot app, not VS Code | His preference |
| 2026-12-23 | The app has its own distinct visual identity, not a Microsoft look | Jose's choice |
| 2026-12-24 | Task branches are uploaded with the saved `jnavas86` Git sign-in. Jose opens and merges each pull request in the browser | The app's GitHub account cannot write to this repository |
| 2026-12-24 | Everything lives in West US 3, not East US 2 | The subscription's App Service quota in East US 2 is 0 for every plan size, so no web app plan can be created there. West US 3 has quota, and was checked for the `gpt-6-luna` model, Foundry Agent Service and Cosmos DB serverless before anything was created |
| 2026-12-24 | No Azure policy blocked the setup. The only block was the East US 2 quota above | The subscription's policies are Microsoft Defender ones |
| 2026-12-24 | The first model deployment is `gpt-6-luna`, Global Standard, capped at 50,000 tokens a minute | The cheapest generally available model in the region that reads images and needs no access request. Task 3a still decides which model reads images |
| 2026-12-24 | The web app runs Python 3.12 on the Basic B1 plan, about $12.40 a month, not the template's Premium plan | Cheapest plan that stays always on. 3.12 is the version on Jose's machine |
| 2026-12-24 | The budget is $50 a month, with email alerts at 50% and 80% spent and when the forecast passes 100%. The alert address is typed at setup and never stored in the repository | Jose's choice. A budget warns and does not stop spending |
| 2026-12-24 | Key sign-in is turned off on the Foundry resource. The web app's identity and Jose's account have the Foundry User role | No keys anywhere. Foundry User is Microsoft's least-privilege role for using a Foundry project |
| 2026-12-24 | `azure.yaml` sits at the repository root, not in `infra/` | It is where the Azure Developer CLI expects it |
| 2026-12-24 | The model call from inside the web app is tested with `az webapp exec`, a preview command | It proves the web app's identity works without adding any app code |
| 2026-12-24 | In a new session, restore the `azd` settings before `azd up`: `azd env new claimsurge` (subscription from the local Azure file, location `westus3`), `azd env config set infra.parameters.budgetAlertEmail` with the address already on the budget, then `azd env refresh` | The settings live in `.azure/`, which each session's folder starts without. Tested from a clean copy: everything came back and `azd up` changed nothing |
| 2026-12-24 | `gpt-6-luna` at medium reasoning effort reads the pictures | 79 of 80 right on made-up before-and-after pairs, median 2.3 seconds, about $0.0003 a pair. `gpt-6.1-terra` got 24 of 24 at low effort but costs about 10 times as much. Details in `docs/evaluation/model-choice.md` |
| 2026-12-24 | `gpt-6.1-terra` is the fallback if `gpt-6-luna` misses the pass mark on the 20-claim benchmark: fewer than 18 of the 20 claims with the right labels | To re-add it: put `{ name: 'gpt-6.1-terra', version: '2026-10-26', capacity: 50 }` in `extraModels` in `infra/main.bicep`, run `azd up`, and give the picture-reading agent that model name. Check first that the misses come from reading pictures |
| 2026-12-24 | The picture test has narrow limits, so the 20-claim benchmark is the real check | Two made-up homes, one seen only from above and one only from the street. Clean pictures, with each "after" edited from its "before". None of the hard cases: wind or flood unclear, or an aerial view showing nothing while damage is reported |
| 2026-12-24 | The `gpt-6.1-terra` deployment is deleted after the comparison | Jose's choice: one part fewer, and quick to add back |
| 2026-12-24 | Made-up pictures are made with `gpt-image-2.5-sunburst` in the Foundry project, by editing the undamaged picture. It is in the setup script at 2 requests a minute | It is generally available, and editing kept each house the same. 10 pictures cost $0.20. Tasks 4b and 6 need it |
| 2026-12-24 | On Jose's machine, make `.venv` with the x64 Python 3.12, `py -V:3.12 -m venv .venv`, not `python -m venv .venv` | Plain `python` there is the ARM64 build. Its one package install failed: the package feed answered 404 for the ARM64 file of `jiter`, which `openai` needs. A retest the same day installed cleanly, so that was a one-off and not proof that ARM64 cannot work. x64 is kept so every session builds the same environment the code is run in |
| 2026-12-24 | Agents are defined in Foundry (Foundry Agent Service). Agent Framework runs them, and the app runs their tools | The plan prefers this if it fits the 60-second limit, and it does. A coordinator with two specialists took a median 22.1 s (slowest 24.4 s) with agents in Foundry, and 17.9 s (slowest 18.6 s) with agents in the app, five runs each, about $0.0016 a claim both ways. `gpt-6-luna` used tools inside Foundry-defined agents, which Microsoft Learn does not state. The test is one made-up claim with a short checklist, so task 12b checks the real time. Results in `scripts/spikes/task3b/results.json` |
| 2026-12-24 | The code stays the one source of each agent. Setup publishes the agents to Foundry from the code, and the app uses the exact version published | A Foundry-defined agent does not accept tool definitions at call time, so they have to be stored in Foundry. This costs one publishing step. It keeps changes reviewed in pull requests and stops a local or portal change from altering the hosted copy |
| 2026-12-24 | For tasks 11 and 12a: an agent that needs pictures is called through its own function, and cost logging must handle streamed replies | `as_tool()` passes only text to a specialist, and it runs the specialist as a stream. Logging that expects a finished reply fails there, as it did in the first try-out |
| 2026-12-24 | Agents stay defined in Foundry after the checklist test | A Foundry-defined agent gave back the five conditions, each with a status and a source, in a valid format 5 of 5 times (app-defined also 5 of 5), median 9.8 s and about $0.0012. The format is stored in the Foundry agent (`PromptAgentDefinition.text`, a strict JSON schema), and the app checks each answer against it. Valid is not the same as right or steady: "the amount is right" came back unsure 3 times and missing 2 times, so task 11 must say what each status means and score the answers on the benchmark. Results in `scripts/spikes/task3b/checklist-results.json` |
| 2026-12-24 | The fallback is agents defined in the app (`Agent` with `FoundryChatClient`) | Same instructions, tools and model, and no publishing step. Tested: the team in a median 17.9 s, and a valid checklist 5 of 5 times. Switch if a later task needs something a Foundry-defined agent can't do, such as tools that change while the app runs ([Microsoft Learn](https://learn.microsoft.com/agent-framework/integrations/by-component/agent-services/foundry)) |

## Still open

- Whether a Zenodo deposit counts as submission, and how the due date applies to a backup submission (mentor)
- The judges' email addresses for the hosted copy
- Whether publishing the repository publicly needs approval at Microsoft, and which license it carries
