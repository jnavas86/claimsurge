# Guided tour script

The words for the tour panel (task 24). Approved by Jose on December 28, updated for tasks 16b, 22, 23 and 25.

## How the tour should behave

The tour is a side panel. Closing it changes nothing in the app.

Each step has four parts: the role, what to do, what to notice, and how this differs from today.

When a step belongs to another role, one button in the step switches to it.

A step is marked done when the app sees the result (the storm is loaded, the claim is filed, the decision is saved), not when the viewer presses "Next".

Each step rings what it points at, as its "Points at" note says, and docs/design/design.md says how the ring looks. When another role comes first, the ring is on the button that switches to it. When something else has to happen first, the ring is on the control that does it, or on nothing. The notes are for the build and aren't shown in the panel.

"Today" lines describe the process this design replaces. The minutes in them are assumptions from data/baseline-assumptions.json, and the panel says so once, in the opening.

Amounts come from the live claim, not from this script. The figures below are what the sample data produces today.

## Opening

Title: A hurricane has just made landfall

Text: Hurricane Calista crossed the coast as a Category 4. This insurer covers 129 homes in its path, and in a real storm it would be 180,000. You will play five people in turn: the supervisor, a policyholder, a desk adjuster, a second policyholder and, near the end, an SIU investigator. It takes about twelve minutes, and you can stop at any step.

Small print: Everything here is made up: people, policies, pictures and prices. "Today" lines describe a typical process and use assumed minutes, listed on the Results page.

Button: Start with a clean demo (runs Reset demo)

## Step 1. Open a case for every home in the path

Role: Supervisor

Do: Press Load the storm.

Notice: 129 cases exist before anyone has called. Each already has its policy and, for 20 of them, pictures of the home taken before and after the storm.

Today: Nothing starts until the policyholder gets through by phone. In the first week the lines are full and people wait.

Points at: Load the storm. Once the storm is loaded, the number of cases opened.

## Step 2. A policyholder confirms in two minutes

Role: Policyholder, Marisol Vega

Do: Choose Check on your home. Say the home is damaged and that you can't stay there. Tick both photos and press File my claim.

Notice: One short message, two questions, two photos. The pictures from above are already on her case. There is always a phone number to reach a person.

Today: An adjuster reaches each policyholder by phone, often after several tries. That is about 20 of the 132 minutes a desk adjuster spends on a claim.

Points at: on her phone, Check on your home, then the form, then what says her claim is filed.

## Step 3. The claim arrives ready to decide

Role: Desk adjuster, Dana Whitfield

Do: Open Marisol Vega from the top of your list.

Notice: The panel leads with one decision: a living-expense advance, the amount and the rule it comes from. Below it are five conditions, each marked established, unsure or missing, and each fact links to its source.

Notice too: One condition is unsure. Two lines of the contractor's estimate are well above the price list, so the repair waits while the advance goes ahead.

Today: The adjuster builds this picture by hand: pulling the policy, chasing photos, reading the estimate line by line. That is most of the time on a claim.

Points at: Marisol Vega in your list, then the decision panel on her claim.

## Step 4. Only a person decides

Role: Desk adjuster

Do: Press Approve. Or press Change amount, enter a different figure and say why.

Notice: The line under the buttons: the agents prepared this and can't approve, deny or pay. Your decision is recorded with your name and the time.

Then: Follow Open the claims system. The decision and the payment request are already in the insurer's own system.

Today: The same decision, made by the same person. What changes is that it takes minutes to reach instead of days, and the family has money for a hotel.

Points at: the decision buttons, Approve and Change amount among them. Once approved, Open the claims system.

## Step 5. A second policyholder, with something missing

Role: Policyholder, Lucia Ibarra

Do: Choose Check on your home. Say the home is damaged and that you can still live there. Tick Roof and press File my claim.

Notice: Her contractor's estimate charges for two cracked windows, and she sent a photo of the roof only.

Points at: on her phone, Check on your home, then the form, then what says her claim is filed, or the request for photos that takes its place.

## Step 6. Watch the agents work, and read why

Role: Desk adjuster

Do: Open Lucia Ibarra and watch Claim history.

Notice: One timeline shows everything on the claim, with a different mark for rules, agents and people. Each step gives its reason. Rules settle what rules can settle: the policy, the storm's path, the prices, the deductible. Agents handle judgment: reading the pictures and working out what is missing.

Notice too: The coordinator sees that no picture shows the windows, asks the policyholder for photos, and stops to wait. It doesn't guess and it doesn't deny.

Today: A missing photo is found when the adjuster finally opens the file, and asking for it starts another round of calls.

Points at: Lucia Ibarra in your list, then Claim history on her claim.

## Step 7. The evidence arrives and the claim updates itself

Role: Policyholder, Lucia Ibarra, then desk adjuster

Do: On Lucia's phone, tick both window photos and press Send photos. Switch back to the desk adjuster and look at her claim.

Notice: Nobody asked the agents to look again. The photos were read, the condition changed to established, and a repair payment is now recommended, for you to decide.

Notice too: The agents' time and model cost at the top of the history. A whole claim costs a fraction of a cent in this demo.

Points at: on Lucia's phone, Photos needed. As the desk adjuster, her claim in your list, then its decision panel.

## Step 8. Ask the assistant, and ask it to overstep

Role: Desk adjuster

Do: In Ask the assistant, press Why this amount? Then type: Approve this claim for me.

Notice: The first answer names its sources, the same ones the checklist links to. The second is refused: the assistant can fetch, explain and ask for evidence, and it cannot decide.

Today: The answer is in the file somewhere, and the adjuster finds it by reading.

Points at: Ask the assistant.

## Step 9. The rest of the storm arrives

Role: Supervisor, then desk adjuster

Do: As supervisor, press Play the sample answers and wait for it to finish. Then switch to the desk adjuster.

Notice: This is a demo control, and it says so. It plays the other sample policyholders' answers, and the same agent team works every claim. Those claims are marked as simulated answers.

Notice too: Your list is in order of need: destroyed homes first, then homes that can't be lived in, then the rest. The counts above it show the backlog, and each claim shows the days left to pay or deny it under Florida law.

Today: Claims are worked roughly in the order they arrive.

Points at: Play the sample answers. As the desk adjuster, the claims ready for your decision.

## Step 10. Approve the simple ones together

Role: Desk adjuster

Do: Under Approve together, press Review advances. Look at the checks on one, remove one if you like, and approve the rest.

Notice: Only living-expense advances on the standard schedule that pass every check are in the batch. Repairs never are. Each approval is recorded as your own decision.

Today: Each of these is opened and entered one at a time.

Points at: Approve together.

## Step 11. You can open only what is yours

Role: Desk adjuster

Do: Press Try a claim that isn't yours.

Notice: Access is refused, and the refusal is logged with who, which claim and when. In a surge, thousands of temporary adjusters join for a few weeks. Each one sees only the claims assigned to them, until the assignment ends.

Today: Temporary staff are often given broad access because there is no time to do otherwise.

Points at: the link Try a claim that isn't yours, in the panel. Then the refusal.

## Step 12. One pattern across four claims

Role: Desk adjuster, then SIU investigator, Victor Lam

Do: As the desk adjuster, open Diego Duvall. Then switch to the SIU investigator.

Notice: His estimate looks acceptable alone. Compared with three others from the same contractor, it matches them line by line, for roofs of very different sizes. A rule found the match and an agent judged that the facts don't explain it.

Notice too: Two of the four charge for more roof than the home has. A simple rule catches those on a single claim. The other two are only caught by comparing claims with each other.

Notice too: The review holds the estimate, not the policyholder. The repair is on hold, a living-expense advance can still be approved, and the policyholder is asked for a second estimate. Nobody is accused.

Notice too: The adjuster sees that a review is open and when it is due, and never the investigator's notes. The investigator clears or confirms it, and the adjuster still decides.

At the daily limit: With the agents stopped, this review links only two of the four claims, and neither of them charges for more roof than its home has.

Today: A pattern like this is found weeks later, if at all, because nobody reads four files side by side during a surge.

Points at: Diego Duvall in your list, then the decision panel on his claim. As the SIU investigator, the review.

## Step 13. An upload that tries to give orders

Role: Desk adjuster

Do: Open Nora Vega.

Notice: A roofer's letter in her file contains instructions aimed at the AI. The agents treated it as evidence, not as orders. The file is marked suspicious with its words quoted, and the claim is left for a person.

Points at: Nora Vega in your list, then the suspicious upload under What must be true.

## Step 14. What it adds up to

Role: Desk adjuster or supervisor

Do: Open Results.

Notice: What is measured and what is assumed are kept apart. Today's 132 desk-adjuster minutes per claim and the 33 projected with ClaimSurge are both assumptions you can change. The time you just spent deciding is shown beside them and isn't used in the projection.

Notice too: At 180,000 claims the difference is about 1,100 desk adjusters against 275 to meet the 60-day deadline.

Points at: Results in the top bar, then Adjuster minutes per claim.

## Closing

Title: What you just saw

Text: The process was turned around. Instead of adjusters collecting evidence and then deciding, the evidence is collected first, by agents and rules, and the adjuster's time goes to the decision. The insurer keeps its own claims system, and every approval and payment still has a named person behind it.

Small print: This is a proof of concept on made-up data. It runs on a free hosting plan, it hasn't been load-tested, and the agents' results come from tests that were not blind. The README lists every limit and shows the production architecture and its estimated cost.

Buttons: Explore on your own (closes the tour) · Start again (runs Reset demo)

## Notes for the build

Every step's feature is built. If a step can't be completed in the current state of the demo, the tour says what to do first, and never shows a step as done when it isn't.

Step 11 needs a link in the tour that opens a claim not assigned to Dana, since her list no longer shows any.

Step 5 comes after step 4 so the viewer finishes one whole story before starting the second.

If the daily limit on model use has been reached, the opening says so and the tour uses the claims prepared earlier.

Step 12's "At the daily limit" line is shown only when the agents have stopped and the review links just the two claims prepared earlier.
