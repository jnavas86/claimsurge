# Claim pictures

**Every picture in this folder is made up and AI-generated (`gpt-image-2.5-sunburst`). None shows a real home, person, storm or claim.** Each JPEG also carries that statement in its file comment.

65 pictures for the 20 benchmark claims, made on December 25, 2026, with five redone on December 26, two on December 27, two window photos added on December 27 and one bedroom ceiling photo added on December 29. All are 1024 by 1024 JPEGs under 300 KB.

## The pictures

One folder per claim. All files listed are made up and AI-generated.

| Claim | Aerial | Photos | Planted aerial level |
| --- | --- | --- | --- |
| CS-2026-00417 | `aerial_before`, `aerial_after` | `photo_roof-from-the-back-yard`, `photo_living-room-ceiling` | major |
| CS-2026-00432 | `aerial_before`, `aerial_after` | `photo_front-of-the-home`, `photo_from-the-back-yard` | destroyed |
| CS-2026-00433 | `aerial_before`, `aerial_after` | none | destroyed |
| CS-2026-00434 | `aerial_before`, `aerial_after` | `photo_from-the-seawall` | destroyed |
| CS-2026-00435 | `aerial_before`, `aerial_after` | `photo_roof-from-the-driveway`, `photo_bedroom-ceiling` | major |
| CS-2026-00436 | `aerial_before`, `aerial_after` | `photo_kitchen-ceiling` | major |
| CS-2026-00437 | `aerial_before`, `aerial_after` | none | minor |
| CS-2026-00438 | `aerial_before`, `aerial_after` | `photo_west-slope` | minor |
| CS-2026-00439 | `aerial_before`, `aerial_after` | `photo_back-fence` | none |
| CS-2026-00440 | `aerial_before`, `aerial_after` | `photo_roof`; sent only when asked: `photo_front-side-window`, `photo_back-side-window`; offered only if she says she can't live there: `photo_bedroom-ceiling` | minor |
| CS-2026-00441 | `aerial_before`, `aerial_after` | none | none |
| CS-2026-00442 | `aerial_before`, `aerial_after` | `photo_south-slope` | minor |
| CS-2026-00443 | `aerial_before`, `aerial_after` | `photo_garage-roof` | minor |
| CS-2026-00444 | `aerial_before`, `aerial_after` | `photo_back-slope` | minor |
| CS-2026-00445 | `aerial_before`, `aerial_after` | `photo_roof` | minor |
| CS-2026-00446 | `aerial_before`, `aerial_after` | `photo_roof` | minor |
| CS-2026-00447 | `aerial_before`, `aerial_after` | `photo_roof` | minor |
| CS-2026-00448 | `aerial_before`, `aerial_after` | `photo_roof`, `photo_dining-room-ceiling` | major |
| CS-2026-00449 | `aerial_before`, `aerial_after` | `photo_roof-with-tarp` | major |
| CS-2026-00450 | `aerial_before`, `aerial_after` | `photo_rear-of-the-home`, `photo_hallway` | major |

`generation-log.json` holds every prompt sent, its source pictures, time, tokens and cost. Where a picture appears more than once, the last entry is the one kept. `reading-results.json` holds the current readings in `calls` and replaced ones in `earlier_calls`.

## Method

1. One "before" aerial per home, from a short description of that home.
2. The aerial "after" is that picture edited, at the planted damage level.
3. Outdoor photos are edited from both aerials, so the roof damage and debris match.
4. Indoor photos are edited from the "before" only.
5. Medium quality. Each picture is then re-compressed on the computer to fit under 300 KB.

## Cost

| What | Cost |
| --- | --- |
| 74 pictures (65 kept and 9 replaced) | $1.66 |
| 72 readings by `gpt-6-luna` | $0.02 |
| **Total, against a $5 limit** | **$1.69** |

## Can `gpt-6-luna` read the planted level?

Medium reasoning effort, the same instructions as task 3a, each aerial pair read three times.

| Run | Right readings | Claims right all three times |
| --- | --- | --- |
| First, on the original pictures (December 25) | 55 of 60 | 17 of 20 |
| After redoing the 00432 and 00434 "after" aerials (December 26) | 57 of 60 | 19 of 20 |

### After the redo

The 00432 and 00434 homes were redone with most walls down, and each was read three more times. All 6 readings were right: destroyed, confidence 0.96 to 0.99. The other 18 claims were not read again. The only miss left is CS-2026-00439.

The new readings do not show that the reader got better. The pictures got easier: the first aerials left most walls standing, so these two claims no longer test a borderline "destroyed" home.

**December 27:** the two 00439 pictures that show the back yard were redone to add the torn pool screen (task 11). Read three more times, the home is still read as minor (0.88 to 0.92): the reader counts the fence and the screen, so the count stays 57 of 60. The task 11 evidence agent is told to judge the house only.

### Original misses, kept on record

| Claim | Planted | Read as | How often | Confidence | What it said |
| --- | --- | --- | --- | --- | --- |
| CS-2026-00439 | none | minor | 3 of 3 | 0.93 to 0.95 | Roof and walls intact, but fence sections have fallen |
| CS-2026-00432 | destroyed | major | 1 of 3 | 0.88 | The visible outside walls remain standing |
| CS-2026-00434 | destroyed | major | 1 of 3 | 0.90 | The outside walls appear to remain standing |

Nothing was regenerated during the first run. Jose then asked for the 00432 and 00434 aerials to be redone, because the pictures did not clearly show their briefs.

- **00439** was expected. The level describes the house, and a fence is a separate structure, but the reader counts the fence. Task 11 should tell the agent to judge the dwelling only.
- **00432 and 00434** are partly the pictures' fault. The brief says at least one wall collapsed, and both aerials show the roof gone with most outside walls still up.
- Confidence does not separate right from wrong here: misses scored 0.88 to 0.95, and right answers 0.87 and higher. Task 3a's idea of marking low confidence as "unsure" would not have caught these.

## Known limits

- **Water behind most homes, left as it is.** Many aerials put a canal or the sea next to the home, although `data/policies.json` marks only CS-2026-00434 as waterfront. The wind-or-flood question must be settled from the policy and storm data, never from these pictures.
- **CS-2026-00432 back yard photo** was remade from the new "after" aerial and matches its damage, but it looks taken from the same side as the front photo, not from the back yard.
- **CS-2026-00439 from above** shows two of the three fallen fence sections; the back fence photo shows all three.
- **Redone photos.** The first seawall redo still showed the middle of the roof standing, so it took a second try with firmer wording.
- **Indoor photos** are tied to the home only by what shows through a window, so "the same home" cannot really be checked.
- **Clean pictures.** Sharp, well lit, and each edited from its "before". They say nothing about accuracy on real storm damage.

## Decisions

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-25 | Outdoor photos are edited from both aerials, not the "before" only | Jose's choice. From the "before" only, the first street photo showed different damage and no debris |
| 2026-12-25 | CS-2026-00439's aerial shows the three fence sections down. Its planted level stays "none" | Jose's choice. The level describes the dwelling. The brief is changed in `scripts/make_data.py`, which writes `data/image-briefs.json` |
| 2026-12-25 | CS-2026-00417's photo "Roof from the street" is renamed "Roof from the back yard" | Jose's choice: that is what the picture shows |
| 2026-12-26 | The 00432 and 00434 "after" aerials, the 00432 front photo and the 00434 seawall photo are redone. The original misses stay on record | Jose's choice: the homes must be unmistakably destroyed, with most walls down |
| 2026-12-26 | The water behind the homes is left as it is, as a known limit | Jose's choice |
| 2026-12-26 | The 00432 back yard photo is redone from the new "after" aerial | Jose's choice: the old one showed more walls standing |
| 2026-12-27 | CS-2026-00439's aerial "after" and back fence photo are redone to show the torn pool screen | Jose's choice: the policyholder reports it and the estimate charges for it, but every picture showed it intact |
| 2026-12-27 | Two close-up photos of cracked windows added for CS-2026-00440, sent only when the app asks for them | Task 12c's photo request loop, approved by Jose. Both were right the first time |
| 2026-12-29 | A bedroom ceiling photo added for CS-2026-00440, offered only if she says she can't live there | Task 12d, from Jose's try-out: she had no picture that could show why. Right the first time: the published evidence agent reads it as inside the home with storm damage, and the house as "minor" |

The 00417 photo was renamed, not remade, so its prompts in `generation-log.json` still say "Roof from the street". The design screenshots in `docs/design` were not re-captured.

## Run it again

The setup doesn't create the image model unless asked. First, in the folder that set it up: `azd env set USE_IMAGE_MODEL true`, then `azd provision`. A copy set up before this switch existed already has the model.

Then, from the repository root, after `az login`. Pictures that already exist are kept. `--only` remakes one. The script stops before total spending passes $5.

```powershell
py -V:3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r scripts\requirements-images.txt
.venv\Scripts\python.exe scripts\make_images.py images --subscription "<subscription name>"
.venv\Scripts\python.exe scripts\make_images.py read --subscription "<subscription name>"
```

`read` accepts `--claims` too. It replaces the readings of the claims it reads and moves the old ones to `earlier_calls`.

Microsoft Learn page used: [Image generation models and the image edit API](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e).
