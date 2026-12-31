# ClaimSurge in production

This page describes how ClaimSurge would run at a real insurer, how that differs from the demo in this repository, and what it would cost each month. It is a design and an estimate. None of it has been built or load-tested.

Written December 26, 2026.

## The short version

- **The demo proves the approach on a small, free footprint.** It runs on a free hosting plan with daily limits, uses made-up data, and stands in for the insurer's systems.
- **Production keeps the same design and changes what surrounds it.** The same web app, agents, checklist and single connector run on a private network, across three zones, with the insurer's real systems behind the connector.
- **The estimated Azure cost is about $2,200 in a normal month and about $9,400 in a hurricane month.** That is roughly 11 cents per claim in a normal month and 5 cents per claim in a surge, before Microsoft 365 licences, imagery and people.
- **The model is the cost that matters.** It is more than half of the hurricane-month estimate. With the more expensive fallback model, the same month costs about $56,700.

## The picture

<img src="../diagrams/production-architecture.svg" width="880" alt="ClaimSurge in production. Policyholders and staff enter through a front door with a web firewall. Behind it, on a private network on Azure, are the web app, the agents, the working material, pictures and documents, monitoring and controls. One connector behind API Management is the only path to the insurer's own claims system, payments, imagery provider and Microsoft 365.">

## The demo beside production

| Topic | The demo | Production |
| --- | --- | --- |
| Hosting | One copy of the web app on the free plan: 60 processor-minutes and 165 MB of data a day, and a first visit of about a minute after 20 quiet minutes (58 seconds, measured once) | A premium plan with at least three copies across three zones, growing automatically during a surge |
| Network | Public addresses protected by Microsoft sign-in. The database is reached through a network security perimeter, a preview feature, so only the hosted web app can read it | A private network. The database, storage and agents have no public address. Visitors enter through a front door with a web firewall |
| Staff sign-in | One demo tenant. Guests are invited by a script and must be assigned to the app | The insurer's own Microsoft Entra tenant, with its sign-in rules. A surge adjuster receives an access package that ends on a set date |
| Policyholder identity | The viewer picks a made-up policyholder from a menu | Policyholders sign in with Microsoft Entra External ID, after the insurer proves who they are |
| Access to a claim | Limited per claim and in time inside the app (built, task 15) | The same rule in the app, plus Microsoft 365 controls: access packages, a contained Teams space per surge adjuster, and DLP rules that stop claim data leaving |
| Claims system and payments | Stand-ins in a separate database, reached only through the connector | The insurer's own systems, reached only through the same connector, behind an API gateway and over a private connection |
| Pictures | 65 made-up, AI-generated pictures for 20 of the 129 homes, kept with the web app | An imagery provider under contract, pictures kept in Azure Blob Storage, and accuracy measured on the insurer's own claims |
| Model | `gpt-6-luna`, processed in any Microsoft region worldwide | The same model processed inside US data zones, with capacity planned for a surge and `gpt-6.1-terra` as the fallback |
| Agents | Defined in Foundry, on a public network | Foundry Agent Service on the private network. This needs a new Foundry account: a private network cannot be added to an existing one |
| Data protection | A serverless database with default backups | A database that grows by the hour, continuous backup, copies across zones, and records kept as long as regulators require |
| Monitoring | The agents' log and a $50 budget alert. Application Insights runs only the optional keep-awake test | Application Insights, alerts someone answers, security monitoring, and accuracy checks that keep running after launch |
| Scale | 200 policies and 20 benchmark claims | Load-tested at 180,000 claims in a week before launch |
| States | Florida only | Each state's rules reviewed and added one by one |

### Why the demo runs this way

The demo subscription enforces its organization's cost and security rules. A nightly process moves web apps to the free plan, and a policy switches off public network access on databases. The demo was built to work inside those rules. No exemption was requested and nothing was worked around. A production subscription at an insurer would have its own rules, and the design above is meant to meet strict ones.

## The parts, and why

**Front door and web firewall.** Azure Front Door Premium receives every visit, filters attacks and reaches the web app over a private link, so the web app itself has no public address. ([Front Door with a private link to App Service](https://learn.microsoft.com/azure/frontdoor/standard-premium/how-to-enable-private-link-web-app))

**Web app.** Azure App Service on a Premium plan, spread across availability zones. Zone redundancy needs at least two copies; three leaves room to lose a zone during a surge. Zone redundancy has no separate charge; the cost is the extra copies. ([Reliability in App Service](https://learn.microsoft.com/azure/reliability/reliability-app-service))

**Agents.** Foundry Agent Service on the insurer's private network, with its storage owned by the insurer. The private network has to be chosen when the Foundry account is created. ([Networking options for Foundry Agent Service](https://learn.microsoft.com/azure/foundry/agents/concepts/networking-options), [Set up private networking](https://learn.microsoft.com/azure/foundry/agents/how-to/virtual-networks))

**Model.** A deployment type that keeps processing inside US data zones, since claim data is personal data. If the region has an interruption, traffic through it is affected, so production needs a plan for a second region. ([Deployment types for Foundry Models](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types))

**Working material.** Azure Cosmos DB with public network access off and private endpoints only, which is Microsoft's first recommendation for this database. The demo's network security perimeter is the second recommendation and is still in preview. ([Secure your Azure Cosmos DB account](https://learn.microsoft.com/azure/cosmos-db/security), [Private endpoints for Azure Cosmos DB](https://learn.microsoft.com/azure/cosmos-db/how-to-configure-private-endpoints))

**Pictures and documents.** Azure Blob Storage with copies in three zones and a private endpoint. Evidence is kept unchanged for as long as regulators require.

**Connector.** The one module that reads and writes the insurer's systems, as in the demo. In production it sits behind Azure API Management, which checks each call, limits the rate and logs it, and it reaches the insurer's systems over a private connection.

**Staff access.** Surge adjusters are added as guests and given an access package that covers their app role and Teams space and ends on a set date. This needs Microsoft Entra ID P2 or Microsoft Entra ID Governance. ([Govern access for external users](https://learn.microsoft.com/entra/id-governance/entitlement-management-external-users), [Onboard external users through an approval process](https://learn.microsoft.com/entra/id-governance/entitlement-management-onboard-external-user))

**Policyholder sign-in.** Microsoft Entra External ID, which is billed by the number of people who sign in each month. ([External ID pricing and billing](https://learn.microsoft.com/entra/external-id/external-identities-pricing))

**Controls that stay the same.** No keys or passwords anywhere: every part proves who it is with a managed identity. Agents never approve, deny, reduce or pay a claim. Every agent action is logged with its reason.

## What it would cost

This is an estimate from published prices and stated assumptions. It has not been checked against a load test, and a real insurer would pay negotiated prices.

### Assumptions

| Assumption | Value | Where it comes from |
| --- | --- | --- |
| Claims in a normal month | 20,000 | The case |
| Claims in a hurricane month | 180,000 | The case: 180,000 in the week after landfall |
| Region and prices | West US 3, pay-as-you-go list prices in US dollars | Azure Retail Prices API, read December 26, 2026 |
| Model | `gpt-6-luna` at $0.10 per million tokens in and $0.50 out | Same source, recorded in `docs/evaluation/model-choice.md` |
| Model work per claim | 4 runs of the agent team, 10 picture readings, 15 questions answered and 1 fraud check: about 3 cents | Each unit cost was measured in tasks 3a and 3b. The counts are assumed |
| Web app | 3 copies of a P1 v3 plan all month, and 10 copies for 14 days of a surge | Assumed. Not load-tested |
| Database | 1,000 request units a second on average in a normal month, and 20,000 for 14 days of a surge. 0.2 MB stored per claim | Assumed. Not load-tested |
| Pictures and documents | 60 MB per claim | Assumed |
| Visits | 150 requests and 30 MB sent per claim | Assumed |
| Logs | 2 MB per claim | Assumed |

### The estimate

| Part | Normal month | Hurricane month |
| --- | --- | --- |
| Models | $584 | $5,256 |
| Web app | $339 | $704 |
| Database | $89 | $863 |
| Pictures and documents (first month stored) | $28 | $248 |
| Front door and web firewall | $384 | $816 |
| Connector gateway (API Management Standard v2) | $700 | $700 |
| Private endpoints (four) | $29 | $29 |
| Logs | $81 | $817 |
| **Total** | **about $2,200** | **about $9,400** |
| **Per claim** | **about 11 cents** | **about 5 cents** |

Surge adjusters' access packages add about $750 a month for every 1,000 adjusters, at the listed $0.75 per active guest.

### What moves the number

- **The model.** With the fallback model, which costs ten times as much per token, the normal month becomes about $7,500 and the hurricane month about $56,700, or about 32 cents per claim. The 20-claim benchmark decides whether the cheaper model is good enough.
- **How much work the agents do per claim.** The 3 cents assumes the 30 pieces of agent work listed above. A claim that needs twice the work costs twice as much in model use.
- **Stored pictures.** Storage is charged every month the data is kept. A year with one hurricane and twelve normal months would reach about $580 a month for pictures and documents, before moving older claims to cheaper storage.
- **The gateway and front door are fixed.** Together they are about half of a normal month. An insurer that already runs them would not pay for them twice.

### What is left out

- Microsoft 365 licences for staff and surge adjusters, which most insurers already hold
- Policyholder sign-in above the free allowance. The first 50,000 people a month are free, and a hurricane month could bring far more. The price per person was not looked up
- Processing inside US data zones, if it is priced above the worldwide rate used here
- A second region for disaster recovery
- Security monitoring tools
- The imagery provider's contract
- Changes to the insurer's own systems, and the cost of building and running the solution: engineers, support staff and the people policyholders are routed to
- Discounts, reservations and taxes

## Before a real launch

From the specification, a real insurer would also need:

- A connection to its claims system, and proof that each policyholder is who they say they are
- Sign-off from legal and from each state's regulator on automated acknowledgment, one-click approval and remote evidence
- Image accuracy measured on its own claims, at close range, and monitored after launch
- The live Microsoft 365 controls, a security review and tested DLP rules
- A staffed route to a person for every agent message, in the languages its policyholders speak
- Load testing at 180,000 claims in a week, and a cost per claim at that volume
- Records kept for as long as regulators require

## Sources

- Prices: [Azure Retail Prices API](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices), read December 26, 2026, for App Service P1 v3 on Linux ($0.155 an hour), Azure Cosmos DB autoscale ($0.012 an hour per 100 request units a second) and storage ($0.25 per GB a month), Blob Storage hot zone-redundant ($0.023 per GB a month), Azure Front Door Premium ($330 a month base, $0.015 per 10,000 requests, $0.0825 per GB sent), API Management Standard v2 ($0.9589 an hour), and log ingestion ($2.30 per GB after the first 5 GB)
- Private endpoint price (about $7.30 a month each): looked up during the build
- Access packages for guests: [Microsoft Entra External ID pricing](https://azure.microsoft.com/pricing/details/microsoft-entra-external-id/), as quoted on Microsoft Q&A
- Measured model costs: `docs/evaluation/model-choice.md` and `decisions.md` in this repository
- Design guidance: the Microsoft Learn pages linked in each section, read in excerpt
