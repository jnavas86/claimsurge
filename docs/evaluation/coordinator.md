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

## The photo request loop (task 12c)

December 27, 2026, with the coordinator's new version published from the code. `python -m tests.model.photo_loop` runs it on CS-2026-00440 from the policyholder's phone, about $0.002. With `--demo-control`, the demo control first works every sample claim, about $0.02.

| On CS-2026-00440 | What happened | Time and cost |
| --- | --- | --- |
| Lucia Ibarra confirms damage with a roof photo | The coordinator has the evidence agent read what arrived. "The amount is right" is unsure, because no picture shows the two windows the estimate charges for. It asks her for photos of both and stops | 34 s from filing to the request on her phone, including connecting the agents for the first time |
| She sends the two window photos | The coordinator starts again by itself and has them read. All five conditions are established, and $2,721 is recommended | 12 s from sending to the updated checklist |
| Whole loop | No model call was retried | 34 s of model calls, $0.0018 |

Model speed varies. Another run the same day, the one in the screenshots, took 13 s of model calls for about the same cost.

On CS-2026-00434, where the pictures can't tell wind from flood, the coordinator ordered a site visit. $400 is above the $150 limit, so the app recorded it for the supervisor, and it waits (23 s, $0.0008). No sample claim made it choose a drone flight: each already has pictures from above.

The demo control worked all 18 sample claims, four at a time, in 80 s for $0.013, with none unanswered and no call retried. That needed the model's limit raised to 150,000 tokens a minute: at 50,000, the same run had 14 calls retried and one claim unanswered.

## On screen as it happens (task 12b)

December 27, 2026. Lucia Ibarra's claim (CS-2026-00440) with the published agents, the app on Jose's computer and the data in memory. The adjuster's claim screen was open the whole time, and a script noted when each step showed on it.

| Loop | She files → the photo request on screen | Her photos → the checklist on screen | Model cost |
| --- | --- | --- | --- |
| 1, agents connecting for the first time | 31 s | 12 s | $0.0020 |
| 2 | 15 s | 13 s | $0.0018 |
| 3, with the idle check every 2 seconds | 26 s | 12 s | $0.0017 |

While the agents worked, each step showed 0.2 to 1.2 seconds after it was logged. A run's first steps wait for the idle screen's next check: up to 5 seconds in loops 1 and 2, which checked every 5 seconds, and about 2 seconds in loop 3.

## Who decides what

| Decided by | What |
| --- | --- |
| Rules | Every checklist status and the recommended amount. No re-reading when nothing has arrived. No second message while one is unanswered, the first message included. Nothing asked when nothing is missing. At most four specialist calls the agents choose on their own on a claim, one of them kept to read a reply; what the adjuster asks for doesn't count. What a policyholder sends is always read, even if the coordinator doesn't ask. A home that can't be lived in with no picture of why: that photo is asked for once, and "I have none" leaves the advance to the adjuster (task 12d). Evidence above $150 waits for the supervisor. When the evidence agent gives no answer, what it would settle is "unsure". |
| Coordinator (agent) | Which specialist to ask next, what to ask the policyholder for, whether to order a drone flight or a site visit, when to stop, and why |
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

## A charge for more roof than the home has (task 23b)

December 28, 2026. CS-2026-00445 and 00447 charge for 2,800 sq ft of shingles on roofs of 1,500 and 1,900 sq ft. Run again with `python -m tests.model.work_claims CS-2026-00445 CS-2026-00447 --runs 2`, about $0.003.

| | With the new amount rule only, 3 runs each | With the rule for what's fetched too, 2 runs each |
| --- | --- | --- |
| The coordinator asked the policyholder for roof photos | 4 of 6 runs | 0 of 4 runs |
| The coordinator ordered a drone flight, which waits for the supervisor | 1 of 6 | 0 of 4 |
| A rule asked for a corrected or second estimate, with both figures | Not built | 4 of 4 |

Photos can't settle a roof's size, and an unanswered request for them would have stopped the SIU review from asking for a second estimate. The coordinator's instructions and version are unchanged: what it's told about the claim now says to get nothing for the roof charge, and its tools refuse a photo or a flight when only that is open.

## A home that can't be lived in (task 12d)

December 29, 2026, after a try-out: as Lucia Ibarra, Jose said her home can't be lived in, sent only the roof photo, and then the conversation ended for her. Walked again with every published agent (`python -m tests.model.photo_loop --unlivable`), about $0.0052:

| Step | What happened |
| --- | --- |
| Filed, with the roof photo | The coordinator asked for both windows and, in the same message, photos of what makes the home unlivable. Her phone offered the two windows and the bedroom ceiling, and "I don't have a photo of why I can't live there" |
| The adjuster asks her assistant to message Lucia | "Lucia hasn't answered the message already sent on Dec 29", and the number on the claim to call |
| Lucia sends the windows only | The repair ($2,721) was proposed. The coordinator tried to ask again and was refused, as it keeps its last call for reading. The rule then asked for just the photo of why |
| She adds "I will try to get a photo of the bedroom tonight." | Read, and not marked as giving orders. The request stayed open |
| She says she has no photo | The $2,400 advance went to the adjuster, with the warning to call first |
| She sends the ceiling after all | Evidence "Complete", and the advance stood on the picture |
| The adjuster asks her assistant for a photo from the doorway | Sent, though the agents had used their four calls |

No agent's instructions or version changed: all of it is rules in ordinary code. No benchmark claim's expected answer changed.

## Limits

- These are made-up claims. The same choices each time on two claims is not a measure across many.
- The supervisor can't answer a request for a drone flight or site visit yet. Task 27 adds that.
