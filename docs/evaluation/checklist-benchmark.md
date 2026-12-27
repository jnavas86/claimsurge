# The checklist on the 20 benchmark claims (task 11)

Every claim, record and picture is made up. **This is not a blind test** (see below), and it says nothing about accuracy on real storm damage.

The checklist's five conditions, the flagged estimate lines and the recommended amount are compared with the answer key, `data/benchmark-expected.json`, for all 20 claims. The evidence agent (`gpt-6-luna` at medium effort, Foundry version 3) reads the pictures and uploads, and the rules in `app/checklist.py` decide every status. Each result is three runs of all 20 claims on December 27, 2026. Numbers are claims right, out of 20.

## First result

| | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| The policy covers it | 20 | 20 | 20 |
| The storm caused it | 20 | 20 | 20 |
| **The amount is right** | **17** | **17** | **17** |
| The policyholder confirmed | 20 | 20 | 20 |
| Nothing looks wrong | 20 | 20 | 20 |
| Estimate lines well above the price list | 20 | 20 | 20 |
| **Recommended amount** | **17** | **17** | **17** |

Every miss, the same three claims in all three runs. The key expected "established". The app said "unsure", so it recommended no amount:

| Claim | Key's amount | Why the app said unsure | What was wrong |
| --- | --- | --- | --- |
| CS-2026-00438 | $2,314 | The estimate charges for gutters, and it saw no damaged gutter | The app. The street photo shows a bent gutter, and the model doesn't see it, even asked about gutters directly |
| CS-2026-00439 | $0, below the deductible | The estimate charges for the pool screen, and it saw it intact | The made-up pictures. The policyholder reports a torn screen, and every picture showed it whole |
| CS-2026-00449 | $5,389 | The estimate charges for siding, and it saw no siding damage | The answer key. Only the estimate mentions siding, and the walls look intact in every picture |

## Two changes after the first result

1. **CS-2026-00439:** the aerial "after" and the back fence photo were redone to show the torn pool screen.
2. **CS-2026-00449: the answer key was changed after seeing the first result.** Its amount is now expected to be "unsure", with no recommended amount, evidence "Incomplete" and nothing ready to decide. Only the estimate mentions siding, so unsure is the correct outcome. The change is in `scripts/make_data.py`.

CS-2026-00438 was left as a miss, and the agent's instructions were not reworded.

## Result after the two changes

| | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| The policy covers it | 20 | 20 | 20 |
| The storm caused it | 20 | 20 | 20 |
| **The amount is right** | **19** | **18** | **19** |
| The policyholder confirmed | 20 | 20 | 20 |
| Nothing looks wrong | 20 | 20 | 20 |
| Estimate lines well above the price list | 20 | 20 | 20 |
| **Recommended amount** | **19** | **19** | **19** |

Every miss:

| Claim | Runs | Why |
| --- | --- | --- |
| CS-2026-00438 | All 3 | The gutter, as before. $2,314 is not recommended |
| CS-2026-00433 | Run 2, amount only | The house was read as "major", not "destroyed", so with no estimate the amount is "missing". Its recommended amount stays right: none, as the policyholder hasn't confirmed |

CS-2026-00433's outside walls mostly still stand in its picture. With these instructions it was read as "major" in 3 of 13 readings.

## Cost and time per claim

| | Per claim |
| --- | --- |
| Cost | About $0.0005, or $0.01 for all 20 |
| Time | Median 5.4 s, slowest 9.5 s |

One model call a claim, with about 3,600 tokens in (mostly the pictures) and 430 out. Timed from one computer, one claim at a time. The web app may differ.

## This is not a blind test

- **The answer key was read to write the scoring check**, so the rules and instructions were written knowing the expected answers.
- **The instructions were changed twice after seeing misses.** The first change asked the agent to look for every part the estimate charges for, and sends pictures at high detail. The first full run after it scored 16 on the amount. The second went back to task 3a's wording of the damage levels, after an added line made CS-2026-00433 read as "major".
- **The key and a picture were changed after the first result** (above).
- **The claims and pictures were made up together** by this project.

It shows that the app reaches the intended outcomes on this set. It does not measure how accurate it would be on real claims.

## Run it again

```powershell
.venv\Scripts\python.exe -m tests.model.score_checklist --runs 3
```

About $0.03. The latest runs are in [`checklist-results.json`](checklist-results.json). The first result's runs are in that file as it was at commit `ac43b59`.
