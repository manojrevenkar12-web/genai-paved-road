# Roadmap and goals

Three quarters. Each goal uses a measure the dashboard already reports, so progress is not a matter of opinion.

## Quarter 1: one front door

- Gateway, redaction, screen and chargeback in production for two volunteer teams, with low and medium tiers only.
- Every GenAI call in the company inventoried, including calls that bypass the gateway.
- Goals:
  - two use cases live through the paved road;
  - 100% of their LLM spend attributed to a team;
  - zero raw `customer` data reaching an external vendor from those use cases.

## Quarter 2: tools and releases

- Tool registry and MCP server for read tools, then fee refunds with ledger checks.
- Eval gate and canary mandatory for anything on the paved road.
- Templates for the four most requested kinds.
- Goals:
  - median days from start to production under 15;
  - no bad release on full traffic for more than one day;
  - screen false refusals under 1% of requests.

## Quarter 3: high risk and scale

- Account changes and identity checks, with approvals routed to operations queues.
- Self-hosted model for restricted data.
- Vendor routing across at least two vendors with failover.
- **Close the payout gap.** Held-out quarters show payout diversions that a person approved are the largest money harm left. Add confirmation of payee and an out-of-band customer confirmation, so a person is not the only check.
- Goals:
  - harmful actions per 10k requests under 1 on held-out style traffic;
  - LLM spend per resolved task down 40% against teams' own vendor choices;
  - 80% of GenAI traffic on the paved road.

## Not doing (yet)

- A general agent framework. Templates and the tool registry cover the use cases in demand; a framework would be built for imagined ones.
- Fine-tuning as a service. Routing and prompts have not run out of headroom.
