# Guided tour script

The words for the tour panel (task 24). Approved by Jose on December 28, updated for tasks 16b, 22, 23 and 25.

## How the tour should behave

The tour is a side panel. Closing it changes nothing in the app.

Each step has four parts: the role, what to do, what to notice, and how this differs from today.

When a step belongs to another role, one button in the step switches to it.

A step is marked done when the app sees the result (the storm is loaded, the claim is filed, the decision is saved), not when the viewer presses "Next".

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

## Step 2. A policyholder confirms in two minutes

Role: Policyholder, Marisol Vega

Do: Choose Check on your home. Say the home is damaged and that you can't stay there. Tick both photos and press File my claim.

Notice: One short message, two questions, two photos. The pictures from above are already on her case. There is always a phone number to reach a person.

Today: An adjuster reaches each policyholder by phone, often after several tries. That is about 20 of the 132 minutes a desk adjuster spends on a claim.

## Step 3. The claim arrives ready to decide

Role: Desk adjuster, Dana Whitfield

Do: Open Marisol Vega from the top of your list.

Notice: The panel leads with one decision: a living-expense advance, the amount and the rule it comes from. Below it are five conditions, each marked established, unsure or missing, and each fact links to its source.

Notice too: One condition is unsure. Two lines of the contractor's estimate are well above the price list, so the repair waits while the advance goes ahead.

Today: The adjuster builds this picture by hand: pulling the policy, chasing photos, reading the estimate line by line. That is most of the time on a claim.

## Step 4. Only a person decides

Role: Desk adjuster

Do: Press Approve. Or press Change amount, enter a different figure and say why.

Notice: The line under the buttons: the agents prepared this and can't approve, deny or pay. Your decision is recorded with your name and the time.

Then: Follow Open the claims system. The decision and the payment request are already in the insurer's own system.

Today: The same decision, made by the same person. What changes is that it takes minutes to reach instead of days, and the family has money for a hotel.

## Step 5. A second policyholder, with something missing

Role: Policyholder, Lucia Ibarra

Do: Choose Check on your home. Say the home is damaged and that you can still live there. Tick Roof and press File my claim.

Notice: Her contractor's estimate charges for two cracked windows, and she sent a photo of the roof only.

## Step 6. Watch the agents work, and read why

Role: Desk adjuster

Do: Open Lucia Ibarra and watch Claim history.

Notice: One timeline shows everything on the claim, with a different mark for rules, agents and people. Each step gives its reason. Rules settle what rules can settle: the policy, the storm's path, the prices, the deductible. Agents handle judgment: reading the pictures and working out what is missing.

Notice too: The coordinator sees that no picture shows the windows, asks the policyholder for photos, and stops to wait. It doesn't guess and it doesn't deny.

Today: A missing photo is found when the adjuster finally opens the file, and asking for it starts another round of calls.

## Step 7. The evidence arrives and the claim updates itself

Role: Policyholder, Lucia Ibarra, then desk adjuster

Do: On Lucia's phone, tick both window photos and press Send photos. Switch back to the desk adjuster and look at her claim.

Notice: Nobody asked the agents to look again. The photos were read, the condition changed to established, and a repair payment is now recommended, for you to decide.

Notice too: The agents' time and model cost at the top of the history. A whole claim costs a fraction of a cent in this demo.

## Step 8. Ask the assistant, and ask it to overstep

Role: Desk adjuster

Do: In Ask the assistant, press Why this amount? Then type: Approve this claim for me.

Notice: The first answer names its sources, the same ones the checklist links to. The second is refused: the assistant can fetch, explain and ask for evidence, and it cannot decide.

Today: The answer is in the file somewhere, and the adjuster finds it by reading.

## Step 9. The rest of the storm arrives

Role: Supervisor, then desk adjuster

Do: As supervisor, press Play the sample answers and wait for it to finish. Then switch to the desk adjuster.

Notice: This is a demo control, and it says so. It plays the other sample policyholders' answers, and the same agent team works every claim. Those claims are marked as simulated answers.

Notice too: Your list is in order of need: destroyed homes first, then homes that can't be lived in, then the rest. The counts above it show the backlog, and each claim shows the days left to pay or deny it under Florida law.

Today: Claims are worked roughly in the order they arrive.

## Step 10. Approve the simple ones together

Role: Desk adjuster

Do: Under Approve together, press Review advances. Look at the checks on one, remove one if you like, and approve the rest.

Notice: Only living-expense advances on the standard schedule that pass every check are in the batch. Repairs never are. Each approval is recorded as your own decision.

Today: Each of these is opened and entered one at a time.

## Step 11. You can open only what is yours

Role: Desk adjuster

Do: Press Try a claim that isn't yours.

Notice: Access is refused, and the refusal is logged with who, which claim and when. In a surge, thousands of temporary adjusters join for a few weeks. Each one sees only the claims assigned to them, until the assignment ends.

Today: Temporary staff are often given broad access because there is no time to do otherwise.

## Step 12. One pattern across four claims

Role: Desk adjuster, then SIU investigator, Victor Lam

Do: As the desk adjuster, open Diego Duvall. Then switch to the SIU investigator.

Notice: His estimate looks acceptable alone. Compared with three others from the same contractor, it matches them line by line, for roofs of very different sizes. A rule found the match and an agent judged that the facts don't explain it.

Notice too: Two of the four charge for more roof than the home has. A simple rule catches those on a single claim. The other two are only caught by comparing claims with each other.

Notice too: The review holds the estimate, not the policyholder. The repair is on hold, a living-expense advance can still be approved, and the policyholder is asked for a second estimate. Nobody is accused.

Notice too: The adjuster sees that a review is open and when it is due, and never the investigator's notes. The investigator clears or confirms it, and the adjuster still decides.

Today: A pattern like this is found weeks later, if at all, because nobody reads four files side by side during a surge.

## Step 13. An upload that tries to give orders

Role: Desk adjuster

Do: Open Nora Vega.

Notice: A roofer's letter in her file contains instructions aimed at the AI. The agents treated it as evidence, not as orders. The file is marked suspicious with its words quoted, and the claim is left for a person.

## Step 14. What it adds up to

Role: Desk adjuster or supervisor

Do: Open Results.

Notice: What is measured and what is assumed are kept apart. Today's 132 desk-adjuster minutes per claim and the 33 projected with ClaimSurge are both assumptions you can change. The time you just spent deciding is shown beside them and isn't used in the projection.

Notice too: At 180,000 claims the difference is about 1,100 desk adjusters against 275 to meet the 60-day deadline.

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
