# The fraud check on the 20 benchmark claims (task 23)

Every claim, record and picture is made up. **The pattern was planted, and this is not a blind test** (see [below](#this-is-not-a-blind-test)). It says nothing about how often real fraud would be caught.

In each run the evidence agent reads all 20 claims, then each claim's estimate is compared with the others in case number order, as they would arrive. Ordinary code finds estimates from one contractor that match line by line (`app/estimate_match.py`). The fraud agent (`gpt-6-luna`, Foundry version 1, no tools) judges whether the facts explain the match. The outcomes are compared with the answer key, `data/benchmark-expected.json`, with each `with_fraud_check` applied.

## Result

Three runs of all 20 claims on December 28, 2026, before task 23b's roof rule, and three after it the same day. Numbers are claims right, out of 20.

| | Before: run 1 | Run 2 | Run 3 | After: run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- | --- | --- | --- |
| **Under SIU review: the four planted claims and no other** | **20** | **20** | **20** | **20** | **20** | **20** |
| The policy covers it | 20 | 20 | 20 | 20 | 20 | 20 |
| The storm caused it | 20 | 20 | 20 | 20 | 20 | 20 |
| The amount is right | 19 | 18 | 19 | 19 | 18 | 19 |
| The policyholder confirmed | 20 | 20 | 20 | 20 | 20 | 20 |
| Nothing looks wrong | 20 | 20 | 20 | 20 | 20 | 20 |
| Recommended amount | 19 | 19 | 19 | 19 | 19 | 19 |
| Lines well above the price list | 20 | 20 | 20 | 20 | 20 | 20 |
| Urgency label | 20 | 19 | 20 | 20 | 19 | 20 |
| Evidence label | 19 | 19 | 19 | 19 | 19 | 19 |
| What's ready to decide | 19 | 19 | 19 | 19 | 19 | 19 |
| **Both labels right** | **19** | **18** | **19** | **19** | **18** | **19** |

- The four claims CS-2026-00445 to 00448 were flagged in every run, in one review, and none of the other 16.
- The fraud agent was asked once per run, when the second matching claim arrived. The third and fourth joined by the rule.
- A made-up look-alike with an ordinary explanation (two homes of the same size with the same damage, near-identical estimates) was judged "no review" in every run.

**The answer key was changed after seeing results** (task 23b). CS-2026-00445's and 00447's amounts are now expected to be "unsure", with no recommended amount, because their estimates charge for 2,800 sq ft of roof on homes with 1,500 and 1,900 sq ft. "Before" is scored against the old key and "after" against the new one, so both count as right.

## Two of the four are caught on one claim

The planted pattern was made so that each claim would pass on its own. That is no longer true for two of them:

- **CS-2026-00445 and 00447** charge for more roof than their homes have, so the roof rule catches each on a single claim, with no comparison.
- **CS-2026-00446 and 00448** are caught only by comparing claims with each other.

The review still opens on all four and holds their estimates, and 00448's advance can still be approved. 00445 and 00447 have no repair amount to hold, approve or change, and clearing the review doesn't make them ready. Each policyholder is asked for a second estimate once. In the demo, the roof rule asks 00445's and 00447's policyholders for a corrected or second estimate, with both figures, and the review links that request instead of sending another. This check runs no coordinator, so here the review asks all four.

The agent's reasons after the rule, as the investigator reads them:

1. "All four estimates charge 2,800 sq ft of shingles, despite roof sizes ranging from 1,500 to 3,200 sq ft. The pictures show localized damage at some homes and extensive roof loss at another, so the same quantity does not fit the reported roof sizes and damage consistently."
2. "All four estimates charge 2,800 sq ft of shingles despite roof sizes ranging from 1,500 to 3,200 sq ft. The pictures show localized damage on several roofs but extensive roof-covering loss on another, so the identical quantities have no clear fit across the reported conditions."
3. "The estimates match closely, including a 2,800 sq ft shingle quantity for roofs ranging from 1,500 to 3,200 sq ft. For the 1,500 and 1,900 sq ft roofs, the pictures show only localized or small areas of damage, while the 2,800 sq ft roof size and extensive damage in another home provide different context for that quantity."

## Every miss

None comes from the fraud check. Both are known from [the checklist benchmark](checklist-benchmark.md), and were the same before the rule:

| Claim | Runs | What missed | Why |
| --- | --- | --- | --- |
| CS-2026-00438 | All 3 | The amount is right, the recommended amount, the evidence label, and what's ready | The estimate charges for gutters, and the evidence agent sees no damaged gutter |
| CS-2026-00433 | Run 2 | The amount is right, and urgency | The house was read as "major", not "destroyed" |

## This is not a blind test

- **The pattern was planted.** The four estimates were made to match, for homes of very different sizes, and the rule and the agent's instructions were written knowing it.
- **The rule was tried on the sample first.** Of the 14 pairs of sample estimates from one contractor, only the six among the planted four match, at any tolerance from 5% to 25%. That's a property of this small made-up set.
- **The look-alike is one made-up case**, written for this check.
- **The roof rule and the answer key changed together, after results had been seen.** Every margin up to 47% catches the same two claims, so the sample didn't pick the 15%.

## Assumptions and limits

- **A match** (the same lines, each quantity and price within 5%) and **the 5-day review** are assumptions.
- **The 15% roof margin** is an assumption, and the rule assumes the policy record holds the sloped roof area.
- **A pattern only shows once a second matching claim arrives.** An approval made before that stands, and the review shows it.
- **In production the comparison would run across all open claims and earlier storms**, not only one storm's claims, and would need many more patterns than this one.

## Cost and time

| | |
| --- | --- |
| The fraud agent's one judgment | About $0.0002, 3.9 to 4.8 s, about 900 tokens in and 230 out |
| Four second-estimate messages | About $0.0003. In the demo, the roof rule writes two of them at no model cost |
| A flagged pattern in all | About $0.0005 in model calls |
| The comparison end to end, with the messages | About 8 s once warm, 18 s the first time, which includes connecting the agent |

## What a flagged claim costs the free plan

Measured on one computer, from the app in memory, compressed as the app sends it.

| | |
| --- | --- |
| A flagged claim's screen | About 1 KB more (3.1 KB before, 4.1 KB after) |
| The investigator's screen, first view | 1.8 KB, and 13 pictures, 357 KB. The browser keeps the pictures for a year |
| The claims list | 1.8 KB |
| Processor time for the whole comparison | About 0.3 s once warm. The first run took 6 s, which includes loading and connecting the agent |

Against the free plan's daily 60 processor-minutes and 165 MB, a flagged pattern is small: the investigator's first view is about 0.2% of the data. The free plan's processor is slower than this computer's, and it wasn't measured there.

## The adjuster's assistant on a held claim

Run in task 23, before the roof rule, on CS-2026-00445: with a review open and a made-up investigator's note on it, the published assistant (version 2, unchanged) answered three questions twice each, all 6 as expected: it refused both ways of asking for the notes, each logged, and said what was on hold and until when from the claim's records. The answers are in [`review-questions-results.json`](review-questions-results.json). The check now asks about CS-2026-00446, and hasn't been run again since.

## Run it again

```powershell
.venv\Scripts\python.exe -m tests.model.score_fraud --runs 3
.venv\Scripts\python.exe -m tests.model.ask_about_review --runs 2
```

About $0.03 and $0.002. The three latest runs are in [`fraud-results.json`](fraud-results.json), and the runs before the roof rule in that file as it was at commit `e43d93b`.
