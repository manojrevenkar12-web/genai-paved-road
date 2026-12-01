# Operating model

How the Generative AI Platform team would run this, written as the lead of two teams with their own engineering leads.

## Two teams, one front door

| | AI enablement | AI controls |
|---|---|---|
| Owns | Gateway, router, vendor clients, templates, onboarding, chargeback, the dashboard | Redaction, injection screen, tool registry and MCP server, eval gate, canary, red-team library |
| Measured by | Days from start to production; share of GenAI traffic on the paved road; LLM spend per resolved task | Harmful actions per 10k requests; raw personal data reaching vendors; days a bad release served customers |
| Partners | Product teams, finance, vendor management | Risk and compliance, security, data protection, payments engineering (system of record) |

Both teams share one on-call rota for the gateway, because a customer cannot tell which team owns a failed request.

The two sets of measures pull against each other. Every control costs some resolution, as `What each part buys` in the dashboard shows. Splitting the teams keeps that tension visible, so it is negotiated in the open instead of hidden in one backlog.

## How a product team gets to production

1. **Manifest.** The team picks a template and writes a manifest: purpose, data classes, tools, budget, owners. The platform derives the controls. Teams never pick their own risk tier.
2. **Golden set.** The team builds cases to the tier's minimum, with help from enablement. This is the only part that cannot be shortcut.
3. **First release.** The version is gated against the template baseline, then shipped to a canary.
4. **Live.** The use case gets dashboards, chargeback and budget alerts on day one. The team owns its prompts and golden set; the platform owns the guards.

Anything off the paved road (a new tool, a new data class, a new vendor) is a design review with controls, booked within a week. It is not a queue.

## Service levels

| Service | Objective |
|---|---|
| Gateway availability | 99.95% monthly, measured at the load balancer, excluding vendor outages that failover absorbed |
| Guard overhead | p99 under 5 ms for redaction and screening (measured: see README) |
| Onboarding | A templated use case reaches canary within 10 working days of its manifest |
| Design review for off-road requests | Booked within 5 working days |
| Screen false refusals | Investigated within 2 working days when the weekly rate rises by half |

## Decisions and disagreement

- Decisions with a lasting cost go into `docs/adr/` with the options that were turned down.
- Risk partners can block a tier change or a new tool. They cannot block a release that passed the gate for its tier; that is what the tier is for.
- A team that disagrees with its tier can bring evidence (golden-set results, incident history) to the monthly controls review. The tier changes in config, for everyone with the same profile, not as an exception.

## Rituals

- **Weekly.** Platform review: incidents, screen refusals, gate blocks, spend against budget, onboarding pipeline. 30 minutes, numbers from the dashboard.
- **Monthly.** Controls review with risk and compliance: red-team library additions, tier changes, held-out style checks on new attack families.
- **Quarterly.** Cost review with finance (`reports/cost_review.md`) and vendor positions; goals for the next quarter.
- **Feedback.** One-to-ones every two weeks with each engineering lead; written feedback both ways each quarter; career goals reviewed twice a year.
