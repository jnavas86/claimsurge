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

## Still open

- Whether a Zenodo deposit counts as submission, and how the due date applies to a backup submission (mentor)
- The judges' email addresses for the hosted copy
- Whether publishing the repository publicly needs approval at Microsoft, and which license it carries
- Whether agents are defined in Foundry or in the app (task 3b decides)
- Which model reads the images (task 3a decides)
