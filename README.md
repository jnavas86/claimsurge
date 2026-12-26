# ClaimSurge

**A hurricane brings an insurer 180,000 claims in a week. ClaimSurge has agents gather the evidence and move each claim forward, so an adjuster only decides.**

> Status: in build. This is a demo on made-up data, not a production system. Nothing below marked "to come" exists yet.
>
> Build progress: the Copilot setup is confirmed (skills, Microsoft Learn, project files). No app code yet.
> Azure is set up by `azd up` in West US 3: an empty web app, a Foundry project whose model is called without keys, and a budget alert. `scripts\check-azure.ps1` checks it.
> One agent can judge damage from a made-up before-and-after pair, with `gpt-6-luna`. The setup also deploys an image model for made-up pictures. [Results and their limits](docs/evaluation/model-choice.md).
> A coordinator and two specialist agents, defined in Foundry, work one made-up claim in about 22 seconds, against a 60-second limit. [Throwaway test and results](scripts/spikes/task3b/).
> Only invited people can open the hosted page: Microsoft sign-in with assignment required and no client secret. `scripts\invite-user.ps1` invites a person and assigns them.

<!-- Opening: link to the hosted demo and a short moving capture of the demo run. Added at tasks 19 and 20. -->

## The problem

A major hurricane brings a US insurer 180,000 claims in a week, against a normal month of 20,000. Contact, evidence, access and fraud checks all wait for the same scarce person: the adjuster.

<!-- Figure: the problem in numbers. To come. -->

## The idea

Agents run the process and adjusters own the decisions. A case is opened before the policyholder calls, agents collect the evidence, and an adjuster is brought in only when there is something to decide.

<!-- Diagram: today's process beside the new one. To come. -->

## What it does

<!-- One line per capability, added as each task is merged, each with one screenshot. -->

## How it works

<!-- Animated architecture diagram: claims moving through the agents and the Azure parts. To come. -->

The solution works on top of the insurer's existing claims system through one connector. It does not replace it.

## Results

<!-- Adjuster minutes, cost per claim, the projection to 180,000 claims, and the test scores. Added at task 29. -->

## Try it

<!-- The hosted link, then how to deploy your own. Added at task 19. -->

### Run it on your own machine

<!-- Added at task 7. -->

## Known gaps

This is a demo. These are simulated or left for later:

- All data is made up, including the images, which are AI-generated. It does not prove accuracy on real storm damage.
- The insurer's claims system, payments, the imagery source, drone flights and site visits are stand-ins.
- Microsoft 365 controls (Entra access packages, Teams, DLP) are documented, not running.
- Only Florida's rules are modeled.
- No real text message or email is ever sent.
- One sign-in guards the hosted copy, for invited people; the tenant's Global Administrators can always get in. Real sign-in for each adjuster is a later phase.

<!-- Add each new gap here as it is found. -->

## Further reading

- [Spec](spec.md)
- [Plan](plan.md)
- [Decisions](decisions.md)

<!-- Architecture, threat model, evaluation and white paper: to come. -->
