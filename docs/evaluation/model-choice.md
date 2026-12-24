# Which model reads the pictures (task 3a)

**Choice: `gpt-6-luna` at medium reasoning effort. Fallback: `gpt-6.1-terra`.**

Every picture is made up and AI-generated. The homes do not exist. Tested on December 24, 2026.

## What was tested

One agent, built with Microsoft Agent Framework, gets a "before" and an "after" picture of a home. It answers with a damage level (none, minor, major or destroyed), a confidence from 0 to 1, and a reason. The code is throwaway: [`scripts/spikes/task3a/damage_spike.py`](../../scripts/spikes/task3a/damage_spike.py).

- **8 pairs:** two made-up homes, each at the four damage levels.
- **Pictures:** `gpt-image-2.5-sunburst` made one "before" picture per home, then edited it once per level. 10 pictures, $0.20.
- **Settings:** no prompt caching, so every call is timed and priced like a new claim.

| | Before | None | Minor | Major | Destroyed |
| --- | --- | --- | --- | --- | --- |
| From above | <img src="../../scripts/spikes/task3a/images/aerial_before.jpg" width="130" alt="Made-up house from above, before"> | <img src="../../scripts/spikes/task3a/images/aerial_none.jpg" width="130" alt="No damage"> | <img src="../../scripts/spikes/task3a/images/aerial_minor.jpg" width="130" alt="Minor damage"> | <img src="../../scripts/spikes/task3a/images/aerial_major.jpg" width="130" alt="Major damage"> | <img src="../../scripts/spikes/task3a/images/aerial_destroyed.jpg" width="130" alt="Destroyed"> |
| From the street | <img src="../../scripts/spikes/task3a/images/street_before.jpg" width="130" alt="Made-up house from the street, before"> | <img src="../../scripts/spikes/task3a/images/street_none.jpg" width="130" alt="No damage"> | <img src="../../scripts/spikes/task3a/images/street_minor.jpg" width="130" alt="Minor damage"> | <img src="../../scripts/spikes/task3a/images/street_major.jpg" width="130" alt="Major damage"> | <img src="../../scripts/spikes/task3a/images/street_destroyed.jpg" width="130" alt="Destroyed"> |

## Results

| Model and reasoning effort | Right level | Median seconds per call | Slowest | Cost per call |
| --- | --- | --- | --- | --- |
| `gpt-6-luna`, low | 23 of 24 | 2.0 | 3.6 | $0.00030 |
| **`gpt-6-luna`, medium** | **79 of 80** | **2.3** | **4.9** | **$0.00032** |
| `gpt-6.1-terra`, low | 24 of 24 | 2.7 | 3.6 | $0.00300 |

- One call reads one pair: about 2,700 tokens in (mostly the two pictures) and under 100 out.
- No answer was off by two levels or more.
- Prices are per million tokens in and out, Global Standard, West US 3, from the Azure Retail Prices API: luna $0.10 and $0.50, terra $1.00 and $5.00.
- Every call is in [`results-low.json`](../../scripts/spikes/task3a/results-low.json) and [`results-medium.json`](../../scripts/spikes/task3a/results-medium.json).

**The two misses** were both luna, both on the undamaged house seen from above, answered "minor". A roof vent casts a shadow in sunshine and looks like a small dark spot under cloud. Luna's confidence was 0.78 and 0.72 on those two; every right answer was 0.91 or higher. Task 11 could use this to mark a condition "unsure", after checking it on more pictures.

## Why `gpt-6-luna`

- It costs about a tenth as much per call as terra, and was not slower.
- It got every damaged pair right, every time.
- **Medium rather than low:** medium adds well under a second and almost no cost. On the pair that failed, low missed 1 time in 3 and medium 1 time in 10. The test is too small to say medium is really better.

## Fallback: `gpt-6.1-terra`

**If `gpt-6-luna` misses the pass mark on the 20-claim benchmark, use `gpt-6.1-terra`.** The pass mark is at least 18 of the 20 claims carrying the two labels their known outcome expects (spec capability 5). The labels depend on more than pictures, so check first that the misses come from reading them.

Terra costs about 10 times as much, was only tested at low effort here, and retires on October 26, 2027. Its deployment was deleted after this test. To add it back:

1. In [`infra/main.bicep`](../../infra/main.bicep), add this line to the `extraModels` list:
   `{ name: 'gpt-6.1-terra', version: '2026-10-26', capacity: 50 }`
2. Run `azd up`. In a new session, restore the `azd` settings first, as [`decisions.md`](../../decisions.md) describes.
3. Give the agent that reads pictures the model name `gpt-6.1-terra`. No app code reads pictures yet.
4. To compare the two again:
   `.venv\Scripts\python.exe scripts\spikes\task3a\damage_spike.py judge --models gpt-6-luna gpt-6.1-terra`

## Limits of this test

- **Two homes, one view each.** One house was only seen from above, the other only from the street. No home was seen from both.
- **Clean pictures.** Sharp, well lit and with nothing in the way. Each "after" picture was edited from its "before", so the two line up exactly. Real photos will not.
- **Easy, outdoor damage.** No tarps, and no ceiling or room photos, although the sample claims have them.
- **None of the hard cases.** No claim where wind or flood is unclear, and no aerial view showing nothing while the policyholder reports damage.
- **Made-up pictures.** This says nothing about accuracy on real storm damage.
- **Timing.** Measured from one computer, one call at a time. The web app, or many claims at once, may differ.

## Run it again

From the repository root, after `azd up` and `az login`:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r scripts\spikes\task3a\requirements.txt
.venv\Scripts\python.exe scripts\spikes\task3a\damage_spike.py images   # keeps pictures that already exist
.venv\Scripts\python.exe scripts\spikes\task3a\damage_spike.py judge    # luna at medium
```

`judge` writes over the results file for the effort it runs.

## Microsoft Learn pages used

- [Using images with an agent](https://learn.microsoft.com/agent-framework/agents/multimodal)
- [Microsoft Foundry model provider](https://learn.microsoft.com/agent-framework/integrations/by-component/model-providers/microsoft-foundry)
- [OpenAI provider](https://learn.microsoft.com/agent-framework/integrations/by-component/model-providers/openai)
- [Structured outputs](https://learn.microsoft.com/agent-framework/agents/structured-outputs)
- [Foundry Models sold by Azure](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)
- [Reasoning models](https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning)
- [Prompt caching](https://learn.microsoft.com/azure/foundry/openai/how-to/prompt-caching)
- [Image generation models](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e) and the [image edit API](https://learn.microsoft.com/azure/foundry/openai/reference-preview-latest)
- [Azure Retail Prices](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)
