# The queue's labels on the 20 benchmark claims (task 13)

Every claim, record and picture is made up. **This is not a blind test**, for the reasons in [the checklist benchmark](checklist-benchmark.md#this-is-not-a-blind-test).

Ordinary code works out each claim's two labels from its checklist and the policyholder's answer (`app/checklist.py`), so they are only as right as the checklist. They are compared with the answer key, `data/benchmark-expected.json`. The task needs at least 18 of the 20 claims to carry both expected labels.

- **Urgency:** Destroyed if the pictures show the house destroyed, else Unlivable if the policyholder says they can't live there, else Standard.
- **Evidence:** Complete when nothing is missing or unsure. A coverage question doesn't count, since that's the adjuster's call.

## Result

Three runs of all 20 claims on December 27, 2026, with `gpt-6-luna` (evidence agent version 3). Numbers are claims right, out of 20.

| | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| **Both labels** | **18** | **19** | **19** |
| Urgency label | 19 | 20 | 20 |
| Evidence label | 19 | 19 | 19 |
| What's ready to decide, which orders the queue | 19 | 19 | 19 |

After task 12a was merged in, one more run gave 18 of 20 with both labels right, missing the same two claims.

## Every miss

Each label miss came with a checklist miss on the same claim, the two known from task 11.

| Claim | Runs | Expected | App showed | The agent's reason |
| --- | --- | --- | --- | --- |
| CS-2026-00438 | All 4 | Evidence Complete, and ready to decide in full | Incomplete, nothing ready | "The pictures show a localized area of missing or damaged roof shingles." It saw no damage to the gutters, which the estimate charges for |
| CS-2026-00433 | Run 1, and the run after the merge | Destroyed | Standard | It read the house as "major": "The roof covering and much of the roof structure have collapsed, exposing the interior. The visible house walls remain standing." |

CS-2026-00433's policyholder hasn't been reached, so in the demo it isn't a claim and isn't in the queue.

## The demo control, run for real

On December 27, 2026, on one computer with the real agent, before task 12a was merged: the storm was loaded, Marisol Vega answered, then the control played the other 18 answers.

| | |
| --- | --- |
| Claims checked | 19, none without an answer |
| Time | 114 seconds, the slowest claim 11.0 |
| Model cost | $0.0098 |
| Queue | 11 claims ready to decide, 8 not ready yet |

## With the roof rule (task 23b)

Three more runs on December 28, 2026, after the roof rule ([the checklist write-up](checklist-benchmark.md#the-roof-rule-and-the-key-changed-again-task-23b)). **The answer key was changed after seeing results:** CS-2026-00445 and 00447 are now expected to be evidence "Incomplete" with nothing ready to decide, because their estimates charge for far more roof than their homes have. "Before" is the result above, against the old key.

| | Before: run 1 | Run 2 | Run 3 | After: run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- | --- | --- | --- |
| **Both labels** | **18** | **19** | **19** | **19** | **18** | **19** |
| Urgency label | 19 | 20 | 20 | 20 | 19 | 20 |
| Evidence label | 19 | 19 | 19 | 19 | 19 | 19 |
| What's ready to decide | 19 | 19 | 19 | 19 | 19 | 19 |

After, CS-2026-00438 missed in all three runs (the gutter), and CS-2026-00433's urgency in run 2 (read as "major"). Every run still has at least 18 of 20.

## The advance's picture (task 12d)

**The label rule changed after a try-out**, on December 29, 2026: evidence also reads Incomplete while an advance waits for a picture of why the home can't be lived in. No expected answer changed, and nothing was re-run. The new rule, applied to what the agent reported in the six recorded runs of both benchmarks, touches only CS-2026-00437, already "Incomplete".

## Run it again

```powershell
.venv\Scripts\python.exe -m tests.model.score_checklist --runs 3 --out docs\evaluation\labels-results.json
```

About $0.03. The three latest runs are in [`labels-results.json`](labels-results.json), and the runs before the roof rule in that file as it was at commit `a4d11b4`.
