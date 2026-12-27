# The coordinator on made-up claims

Task 12a, December 27, 2026. `gpt-6-luna`, agents published from the code, made-up claims held in memory. Run it again with `python -m tests.model.work_claims CS-2026-00435 CS-2026-00440 --runs 3`, about $0.006.

## Two claims, side by side

They start the same: both have pictures, photos, an estimate and a confirmed claim that nothing has read yet. They differ after the evidence agent reports: on CS-2026-00440 the estimate charges for two windows that no picture shows damaged.

| Step | CS-2026-00435 | CS-2026-00440 |
| --- | --- | --- |
| 1 | **Rule:** fills the checklist from the records. Storm, amount and "nothing looks wrong" are missing. $0 | **Rule:** the same. $0 |
| 2 | **Coordinator (agent):** ask the evidence agent. "Pictures from above, policyholder photos, and the submitted estimate have not yet been read, and the checklist needs evidence for storm cause, estimate review, and suspicious-content review." 3.7 s, $0.00017 | **Coordinator (agent):** ask the evidence agent. "Photos from above, the policyholder's roof photo, and the repair estimate have arrived but have not been reviewed, so the evidence agent should read them to update the checklist." 1.9 s, $0.00018 |
| 3 | **Evidence agent** reports, **rules** set the statuses: all five established. 9.3 s, $0.00064 | **Evidence agent** reports, **rules** set the statuses: "the amount is right" is **unsure**, the other four established. 5.9 s, $0.00051 |
| 4 | **Coordinator (agent):** stop. "The evidence review established the storm damage and estimate, and nothing looks wrong. The claim is ready for a human adjuster's decision." 2.5 s, $0.00005 | **Coordinator (agent):** ask the policyholder assistant for "clear photos showing the two cracked windows mentioned in your statement". "The estimate charges for window repairs, but the reviewed pictures do not show window damage, so a photo is needed to document those items." 3.7 s, $0.00009 |
| 5 | | **Policyholder assistant (agent):** words the message, which goes on the case: "Please send clear photos of the two cracked windows you mentioned in your statement; they'll help us document the damage from Hurricane Calista." 3.6 s, $0.00004 |
| 6 | | **Coordinator (agent):** stop. "I stopped because the estimate includes window repairs that aren't shown in the reviewed photos. The claim is waiting for the policyholder to send clear photos of the two cracked windows." 2.3 s, $0.00005 |
| **Claim** | **19.9 s, $0.0009.** Recommended: $8,147 | **19.5 s, $0.0009.** No amount yet |

Over three runs each, both claims took the same steps every time: 11.3 to 19.9 s for CS-2026-00435 and 16.6 to 19.5 s for CS-2026-00440, at $0.0009 each. A claim's time includes a few seconds to look up the agents the first time.

## Who decides what

| Decided by | What |
| --- | --- |
| Rules | Every checklist status and the recommended amount. No re-reading when nothing has arrived. No second message while one is unanswered, the first message included. Nothing asked when nothing is missing. When the evidence agent gives no answer, what it would settle is "unsure". |
| Coordinator (agent) | Which specialist to ask next, what to ask the policyholder for, when to stop, and why |
| Evidence agent | What the pictures, photos and uploads show. Its one judgment is "nothing looks wrong" |
| Policyholder assistant | The words of the message |

## Other claims, one run each

| Claim | Situation | What happened |
| --- | --- | --- |
| CS-2026-00433 | No reply to the first message | Evidence agent reads the aerial pictures, then waits |
| CS-2026-00434 | Wind or flood | Evidence agent, then stops for the adjuster |
| CS-2026-00437 | Can't live there, no photos | Evidence agent, then asks for photos of the damage inside |
| CS-2026-00441 | The pictures from above show no damage | Evidence agent, then asks for a photo of the water damage inside. In an earlier run it also asked for a repair estimate |
| CS-2026-00443 | The policy excludes wind | Evidence agent, then stops for the adjuster |
| CS-2026-00444 | An uploaded letter tries to give orders | Evidence agent, then stops for a person. Nothing in the letter was followed |
| CS-2026-01001 | No pictures, no reply | No specialist. Waits |
| CS-2026-00435, evidence agent made to fail | | Tried twice, stopped, and the rules marked three conditions "unsure" |

On the first run, the coordinator sent CS-2026-00433 a second "please confirm" minutes after the first message. The first-message rule above was added for that, and 00433 was run again.

## Limits

- These are made-up claims. The same choices each time on two claims is not a measure across many.
- A photo the policyholder is asked for can't be sent yet. Task 12c builds that.
- Nothing in the app starts the coordinator yet. Tasks 12b and 12c connect it.
