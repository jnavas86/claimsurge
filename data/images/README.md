# Claim pictures

**Every picture in this folder is made up and AI-generated (`gpt-image-2.5-sunburst`). None shows a real home, person, storm or claim.** Each JPEG also carries that statement in its file comment.

62 pictures for the 20 benchmark claims, made on December 25, 2026. All are 1024 by 1024 JPEGs under 300 KB.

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
| CS-2026-00440 | `aerial_before`, `aerial_after` | `photo_roof` | minor |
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

`generation-log.json` holds every prompt sent, its source pictures, time, tokens and cost. `reading-results.json` holds every reading.

## Method

1. One "before" aerial per home, from a short description of that home.
2. The aerial "after" is that picture edited, at the planted damage level.
3. Outdoor photos are edited from both aerials, so the roof damage and debris match.
4. Indoor photos are edited from the "before" only.
5. Medium quality. Each picture is then re-compressed on the computer to fit under 300 KB.

## Cost

| What | Cost |
| --- | --- |
| 63 pictures (62 kept and 1 replaced) | $1.36 |
| 63 readings by `gpt-6-luna` (60 in the final run, 3 earlier) | $0.02 |
| **Total, against a $5 limit** | **$1.38** |

## Can `gpt-6-luna` read the planted level?

Medium reasoning effort, the same instructions as task 3a, each aerial pair read three times. **55 of 60 readings were right.** 17 of the 20 claims were right all three times.

| Claim | Planted | Read as | How often | Confidence | What it said |
| --- | --- | --- | --- | --- | --- |
| CS-2026-00439 | none | minor | 3 of 3 | 0.93 to 0.95 | Roof and walls intact, but fence sections have fallen |
| CS-2026-00432 | destroyed | major | 1 of 3 | 0.88 | The visible outside walls remain standing |
| CS-2026-00434 | destroyed | major | 1 of 3 | 0.90 | The outside walls appear to remain standing |

Nothing was regenerated because of a miss.

- **00439** was expected. The level describes the house, and a fence is a separate structure, but the reader counts the fence. Task 11 should tell the agent to judge the dwelling only.
- **00432 and 00434** are partly the pictures' fault. The brief says at least one wall collapsed, and both aerials show the roof gone with most outside walls still up.
- Confidence does not separate right from wrong here: misses scored 0.88 to 0.95, and right answers 0.87 and higher. Task 3a's idea of marking low confidence as "unsure" would not have caught these.

## Known problems

- **Water behind most homes.** Many aerials put a canal or the sea next to the home, although `data/policies.json` marks only CS-2026-00434 as waterfront. This could matter wherever wind or flood is judged.
- **CS-2026-00434 seawall photo** does not show its brief. It is taken from the front, not the seawall, and the lower walls are not washed out.
- **CS-2026-00432 front photo** shows the porch still standing, not a front wall collapsed outward.
- **Indoor photos** are tied to the home only by what shows through a window, so "the same home" cannot really be checked.
- **Clean pictures.** Sharp, well lit, and each edited from its "before". They say nothing about accuracy on real storm damage.

## Decisions

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-25 | Outdoor photos are edited from both aerials, not the "before" only | Jose's choice. From the "before" only, the first street photo showed different damage and no debris |
| 2026-12-25 | CS-2026-00439's aerial shows the three fence sections down. Its planted level stays "none" | Jose's choice. The level describes the dwelling. The brief is changed in `scripts/make_data.py`, which writes `data/image-briefs.json` |
| 2026-12-25 | CS-2026-00417's photo "Roof from the street" is renamed "Roof from the back yard" | Jose's choice: that is what the picture shows |

The 00417 photo was renamed, not remade, so its prompts in `generation-log.json` still say "Roof from the street". The design screenshots in `docs/design` were not re-captured.

## Run it again

From the repository root, after `az login`. Pictures that already exist are kept. `--only` remakes one. The script stops before total spending passes $5.

```powershell
py -V:3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r scripts\requirements-images.txt
.venv\Scripts\python.exe scripts\make_images.py images --subscription "<subscription name>"
.venv\Scripts\python.exe scripts\make_images.py read --subscription "<subscription name>"
```

`read` writes over `reading-results.json`.

Microsoft Learn page used: [Image generation models and the image edit API](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e).
