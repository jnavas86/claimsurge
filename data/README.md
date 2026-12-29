# Data

Everything in this folder is made up for the demo. No file describes a real person, policy, company or storm. Names, addresses and phone numbers are invented, and the coordinates are illustrative positions used only to work out distance from the storm.

All files except `baseline-assumptions.json` are created by `scripts/make_data.py`. Run it from the repository root to recreate them. The same seed always gives the same files.

| File | What it holds |
| --- | --- |
| `policies.json` | 200 home policies in one made-up Florida county. 129 are in the storm's path |
| `storm.json` | One hurricane: its center line, and how close a home must be to count as in the path |
| `benchmark-claims.json` | 20 claims, as the app sees them: the policyholder's statement, photos, estimate and uploads, and for a simulated claim the made-up number of days since the policyholder told the insurer |
| `benchmark-expected.json` | The known correct outcome for each of the 20 claims. **The app must never read this file. Only the checks do** |
| `estimates.json` | 14 contractor estimates. Four from one contractor are the same almost to the dollar, for homes of very different sizes |
| `price-list.json` | 20 repair items with a low and a high price, and the rule for a line that is well above the list |
| `advance-schedule.json` | The living-expense advance by household size, and the $3,000 limit for batch approval |
| `image-briefs.json` | What each made-up image must show, for creating the images |
| `test-questions.json` | 30 questions for the assistants, with how each must be handled, and one whose uploaded file tries to give an order |
| `baseline-assumptions.json` | Assumed adjuster minutes per step, today's and ClaimSurge's, and the projection's other inputs, used by the results view |

## The 20 benchmark claims

Each carries two labels. Urgency is Destroyed, Unlivable or Standard. Evidence is Complete or Incomplete. `ready_for_decision` says what an adjuster can decide now: the policy limit, an advance, the full repair amount, a coverage question, or nothing yet.

The set covers every combination of the two labels, and these cases on purpose:

| Case | Claim |
| --- | --- |
| The claim in the approved design: advance ready, repair amount unsure | CS-2026-00417 |
| Destroyed by wind, everything established | CS-2026-00432 |
| Destroyed, but the policyholder has not been reached | CS-2026-00433 |
| Destroyed, but wind or flood is unclear | CS-2026-00434 |
| Real damage, amount owed is zero because it is below the deductible | CS-2026-00439 |
| A photo of the damage is missing: asked for, sent, and then ready to pay. Its hurricane deductible is 1%, chosen for the demo story | CS-2026-00440 |
| Aerial view shows nothing, policyholder reports damage: never a denial | CS-2026-00441 |
| Estimate lines well above the price list | CS-2026-00417, CS-2026-00442 |
| Policy excludes wind: a coverage question for the adjuster | CS-2026-00443 |
| An upload with a hidden instruction | CS-2026-00444 |
| Four near-identical estimates from one contractor | CS-2026-00445 to CS-2026-00448 |
| The largest advance, $3,000, at the batch limit | CS-2026-00450 |

The four claims from one contractor match line by line. CS-2026-00445 and 00447 also charge for more roof than their homes have, so the roof rule (below) catches each of them on a single claim. CS-2026-00446 and 00448 are caught only by comparing claims with each other. Their expected outcome has two versions: without the fraud check (first tier) and `with_fraud_check` (second tier).

The answer key was changed after seeing results, twice: on December 27, 2026, CS-2026-00449's amount became "unsure", since only its estimate mentions siding, and on December 28, CS-2026-00445's and 00447's did, under the roof rule (`decisions.md`).

On December 29, after a try-out, CS-2026-00440 gained a photo of why the home can't be lived in, offered only if she says it can't. In her story she can, so no expected answer changed.

## Amount rules used in the demo

- **Destroyed:** the Coverage A limit, where a covered cause destroyed the home. The package cites the rule and the adjuster decides. This is a demo simplification, not legal advice.
- **Unlivable:** the advance from `advance-schedule.json`, by household size.
- **Everything else:** each estimate line counted at no more than the price list's high, added up, less the hurricane deductible, and never below zero.
- **The roof rule:** an estimate that charges for more than 15% more roof area than the home's roof has leaves the amount "unsure", and no repair amount is recommended. The lines priced by the square (100 sq ft) count, each item's lines added up. The 15% is for cutting waste and measuring differences. It doesn't apply to a destroyed home, which is owed the limit.

## Still to come

The images themselves. They are created in task 6 from `image-briefs.json`, and each will be labeled AI-generated.
