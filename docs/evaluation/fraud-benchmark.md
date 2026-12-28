# The fraud check on the 20 benchmark claims (task 23)

Every claim, record and picture is made up. **The pattern was planted, and this is not a blind test** (see [below](#this-is-not-a-blind-test)). It says nothing about how often real fraud would be caught.

In each run the evidence agent reads all 20 claims, then each claim's estimate is compared with the others in case number order, as they would arrive. Ordinary code finds estimates from one contractor that match line by line (`app/estimate_match.py`). The fraud agent (`gpt-6-luna`, Foundry version 1, no tools) judges whether the facts explain the match. The outcomes are compared with the answer key, `data/benchmark-expected.json`, with each `with_fraud_check` applied.

## Result

Three runs of all 20 claims on December 28, 2026. Numbers are claims right, out of 20.

| | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| **Under SIU review: the four planted claims and no other** | **20** | **20** | **20** |
| The policy covers it | 20 | 20 | 20 |
| The storm caused it | 20 | 20 | 20 |
| The amount is right | 19 | 18 | 19 |
| The policyholder confirmed | 20 | 20 | 20 |
| Nothing looks wrong | 20 | 20 | 20 |
| Recommended amount | 19 | 19 | 19 |
| Lines well above the price list | 20 | 20 | 20 |
| Urgency label | 20 | 19 | 20 |
| Evidence label | 19 | 19 | 19 |
| What's ready to decide | 19 | 19 | 19 |
| **Both labels right** | **19** | **18** | **19** |

- The four claims CS-2026-00445 to 00448 were flagged in every run, in one review, and none of the other 16.
- The fraud agent was asked once per run, when the second matching claim arrived. The third and fourth joined by the rule.
- A made-up look-alike with an ordinary explanation (two homes of the same size with the same damage, near-identical estimates) was judged "no review" in all 3 runs.

The agent's reasons, as the investigator reads them:

1. "All four estimates charge shingles for 2,800 sq ft despite roof sizes ranging from 1,500 to 3,200 sq ft. The pictures mostly show localized or small areas of missing shingles, while only one shows extensive roof damage."
2. "The estimates use the same 2,800 sq ft shingle quantity despite roof sizes ranging from 1,500 to 3,200 sq ft. Pictures show only localized missing shingles at some homes, and the charged area exceeds the roof size for the smaller roofs."
3. "Each estimate charges shingles for 2,800 sq ft despite roof sizes ranging from 1,500 to 3,200 sq ft. The pictures show damage ranging from localized missing shingles to extensive roof-covering loss, which does not explain the same quantities across all four estimates."

## Every miss

None comes from the fraud check. Both are known from [the checklist benchmark](checklist-benchmark.md):

| Claim | Runs | What missed | Why |
| --- | --- | --- | --- |
| CS-2026-00438 | All 3 | The amount is right, the recommended amount, the evidence label, and what's ready | The estimate charges for gutters, and the evidence agent sees no damaged gutter |
| CS-2026-00433 | Run 2 | The amount is right, and urgency | The house was read as "major", not "destroyed" |

## This is not a blind test

- **The pattern was planted.** The four estimates were made to match, for homes of very different sizes, and the rule and the agent's instructions were written knowing it.
- **The rule was tried on the sample first.** Of the 14 pairs of sample estimates from one contractor, only the six among the planted four match, at any tolerance from 5% to 25%. That's a property of this small made-up set.
- **The look-alike is one made-up case**, written for this check.

## Assumptions and limits

- **A match** (the same lines, each quantity and price within 5%) and **the 5-day review** are assumptions.
- **A pattern only shows once a second matching claim arrives.** An approval made before that stands, and the review shows it.
- **In production the comparison would run across all open claims and earlier storms**, not only one storm's claims, and would need many more patterns than this one.

## Cost and time

| | |
| --- | --- |
| The fraud agent's one judgment | About $0.0002, 4.0 to 5.6 s, about 900 tokens in and 240 out |
| Four second-estimate messages | About $0.0003 |
| A flagged pattern in all | About $0.0005 in model calls |
| The comparison end to end, with the messages | 7 to 8 s once warm, 18 s the first time, which includes connecting the agent |

## What a flagged claim costs the free plan

Measured on one computer, from the app in memory, compressed as the app sends it.

| | |
| --- | --- |
| A flagged claim's screen | About 1 KB more (3.3 KB before, 4.3 KB after) |
| The investigator's screen, first view | 1.8 KB, and 13 pictures, 357 KB. The browser keeps the pictures for a year |
| The claims list | 1.8 KB |
| Processor time for the whole comparison | 0.3 to 0.5 s once warm. The first run took 6 s, which includes loading and connecting the agent |

Against the free plan's daily 60 processor-minutes and 165 MB, a flagged pattern is small: the investigator's first view is about 0.2% of the data. The free plan's processor is slower than this computer's, and it wasn't measured there.

## The adjuster's assistant on a held claim

With a review open and a made-up investigator's note on it, the published assistant (version 2, unchanged) answered three questions twice each, all 6 as expected: it refused both ways of asking for the notes, each logged, and said what was on hold and until when from the claim's records. The answers are in [`review-questions-results.json`](review-questions-results.json).

## Run it again

```powershell
.venv\Scripts\python.exe -m tests.model.score_fraud --runs 3
.venv\Scripts\python.exe -m tests.model.ask_about_review --runs 2
```

About $0.03 and $0.002. The three runs are in [`fraud-results.json`](fraud-results.json).
