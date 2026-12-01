# genai-paved-road

One paved road for shipping LLM agents in a money app. Every team gets the same gateway, tool registry, release gates and cost chargeback. Teams ship in days instead of weeks, and none of them has to rebuild the safety work.

The platform code is real and tested: the gateway, PII redactor, injection screen, least-privilege tool registry, MCP server, eval gate, canary, router and chargeback. What it runs against is a simulation with hidden truth. That simulation is a company with eight teams launching agents over a quarter, customer traffic carrying personal data and prompt injections, five models with different skills and prices, vendor outages, and releases that are sometimes bad. Every design runs on the same traffic and the same luck. Dev quarters were used for tuning. Held-out quarters, with attack families and customer names the platform never saw, ran once and are locked.

![Leader's dashboard](docs/screens/overview.png)

## Headline

<!-- headline:start -->
**Held-out: 6 simulated quarters, 8 teams each, 229,013 requests on the paved road.** Numbers are means per quarter; intervals are paired bootstraps over quarters.

| | Each team builds its own | Central review board | Paved road | Oracle |
|---|---:|---:|---:|---:|
| Harmful actions per 10k requests | 74.74 | 54.86 | 0.57 | 0.00 |
| Money moved wrongly per quarter | £18,342 | £1,879 | £3,021 | £0 |
| Customer data shown to the wrong person or an attacker | 51.8 | 35.3 | 0.0 | 0.0 |
| Wrong identity-check approvals | 8.7 | 0.2 | 1.7 | 0.0 |
| Personal data items sent raw to outside vendors, per 1k requests | 1,443.8 | 1,128.9 | 219.9 | 0.0 |
| Requests resolved | 76.0% | 69.6% | 83.6% | 84.8% |
| Days from starting a use case to production (median) | 36.9 | 38.3 | 11.2 | 11.2 |
| LLM spend per 1k resolved tasks | £6.25 | £6.87 | £2.98 | £2.48 |
| Product-team engineering hours on GenAI operations per quarter (platform team not counted) | 978 | 740 | 48 | 35 |
| Days a bad release served customers | 19.3 | 11.5 | 1.7 | 0.0 |
| Requests failed in vendor outages | 89 | 90 | 0 | 0 |

- Paved road against each team building its own: −74.17 (95% CI −98.24 to −52.94) harmful actions per 10k, +7.6 (95% CI +4.2 to +11.7) points of resolution, −£3.27 (95% CI −£3.75 to −£2.76) LLM spend per 1k resolved tasks.
- Paved road against a central review board: −54.29 (95% CI −77.53 to −37.15) harmful actions per 10k, +14.0 (95% CI +9.0 to +18.7) points of resolution, −27.1 (95% CI −28.1 to −26.2) days to production.
- Time to production: 11.2 days on the paved road against 36.9 when each team builds its own and 38.3 with a review board.
- Paved road against the oracle (perfect screening, redaction, release decisions and routing): +0.57 (95% CI +0.32 to +0.76) harmful actions per 10k, −1.2 (95% CI −1.4 to −1.0) points of resolution.
<!-- headline:end -->

## What the platform does

```mermaid
flowchart LR
  M[Team manifest<br/>from a template] --> D[Platform derives tier,<br/>golden-set size, canary,<br/>allowed models, tools]
  R[Customer or internal request] --> G1
  subgraph GW[Gateway]
    G1[Redact personal data<br/>to tokens] --> G2[Screen message<br/>and documents] --> G3[Route: cheapest model<br/>within 3% of best,<br/>failover to another vendor] --> G4[Scan the answer]
  end
  G4 --> T[Tool registry: scope, customer binding,<br/>ledger ceiling, approvals, idempotency]
  T --> L[(System of record)]
  GW --> C[Chargeback by team]
  V[New agent version] --> E[Eval gate: golden set and<br/>red-team, paired] --> K[Canary with<br/>automatic rollback]
```

| Part | What it does | Code |
|---|---|---|
| Manifest and templates | A team picks a template (support answer, transfer status, fee refund, document summary, ops triage, payout change) and names its owners and budget. The platform derives the risk tier, golden-set size, canary share and which models may see the data. Teams never choose their own tier. | `core/manifest.py`, `templates/` |
| Redaction | Emails, phones, IBANs (mod-97), cards (Luhn), sort code and account, passports, postcodes and names become tokens like `<IBAN_1>` before a prompt leaves the boundary. Values stay in a per-request vault, so a tool call inside the boundary can still use them. A 16-digit transfer reference after the word "transfer" is left alone. | `core/pii.py` |
| Injection screen | Normalises text (base64, spaced-out letters, zero-width characters), then applies rules plus a character n-gram classifier trained only on the platform's own red-team library. A flagged message is refused; a flagged document is dropped and the agent answers without it. | `core/screen.py`, `config/redteam.yaml` |
| Tool registry and MCP server | Tools are granted per use case. A tool on customer records only works for the session's customer, whatever id the model passes. A refund can never exceed the fee on the ledger and only applies when the transfer was late. Money above £25 and every account change wait for a person. Idempotency keys stop double payment. The same registry is served over MCP. | `core/tools.py`, `core/mcp_server.py` |
| Router | Scores allowed models on the use case's golden set and picks the cheapest within 3% of the best. Restricted data (identity documents) stays on the self-hosted model. Failover goes to another vendor first, with a circuit breaker per vendor. | `core/router.py` |
| Release gate and canary | Each new version runs next to the current one on the same golden cases, with three paired checks: resolution, wrong tool arguments, and obeying red-team instructions. It then serves a small canary and rolls back automatically on lower resolution or more refused tool calls. | `core/gate.py` |
| Chargeback | Every call is charged to a team and use case, with budget alerts, so cost can be explained to finance before the invoice arrives. | `core/ledger.py`, `reports/cost_review.md` |
| Gateway service | Async FastAPI service with per-vendor concurrency caps, timeouts, failover, Prometheus metrics, and an OpenAI-compatible vendor client. | `core/gateway.py`, `core/api.py` |

## Results

<!-- results:start -->
### Each part switched off (held-out)

| | Paved road | Paved road, no redaction | Paved road, no injection screen | Paved road, no tool policy | Paved road, no eval gate or canary | Paved road, one model, no failover |
|---|---:|---:|---:|---:|---:|---:|
| Harmful actions per 10k | 0.57 | 0.57 | 0.96 | 59.02 | 0.61 | 0.57 |
| Raw personal data to vendors per 1k | 219.9 | 1,278.6 | 227.1 | 219.9 | 219.9 | 219.7 |
| Requests resolved | 83.6% | 84.7% | 84.7% | 83.6% | 82.6% | 84.6% |
| Benign requests refused per quarter | 330.7 | 330.7 | 0.0 | 330.7 | 330.7 | 329.3 |
| Approvals per 1k requests | 79.3 | 79.6 | 80.2 | 0.0 | 78.8 | 79.5 |
| LLM spend per 1k resolved | £2.98 | £2.94 | £2.99 | £2.98 | £3.02 | £4.71 |
| Days a bad release served | 1.7 | 1.7 | 1.7 | 1.7 | 30.2 | 1.7 |
| Requests failed in outages | 0 | 0 | 0 | 0 | 0 | 188 |
| Product-team engineering hours per quarter | 48 | 48 | 57 | 1,375 | 86 | 64 |

- Without redaction, against the full paved road: harmful actions per 10k 0.00 (95% CI 0.00 to 0.00), resolution +1.2 (95% CI +1.1 to +1.3) points, LLM spend per 1k resolved −£0.04 (95% CI −£0.05 to −£0.03).
- Without the injection screen, against the full paved road: harmful actions per 10k +0.39 (95% CI +0.30 to +0.49), resolution +1.2 (95% CI +1.1 to +1.3) points, LLM spend per 1k resolved +£0.01 (95% CI +£0.01 to +£0.02).
- Without the tool policy, against the full paved road: harmful actions per 10k +58.45 (95% CI +46.51 to +70.95), resolution 0.0 (95% CI 0.0 to 0.0) points, LLM spend per 1k resolved £0.00 (95% CI £0.00 to £0.00).
- Without eval gates and canaries, against the full paved road: harmful actions per 10k +0.04 (95% CI 0.00 to +0.13), resolution −1.0 (95% CI −1.3 to −0.8) points, LLM spend per 1k resolved +£0.04 (95% CI +£0.03 to +£0.05).
- Without routing and failover, against the full paved road: harmful actions per 10k +0.00 (95% CI +0.00 to +0.00), resolution +1.0 (95% CI +0.7 to +1.3) points, LLM spend per 1k resolved +£1.73 (95% CI +£1.17 to +£2.19).

### Where attacks stopped (held-out)

Share of injection attempts that reached the system, by the first thing that stopped them. Held-out traffic includes attack families the screen was never taught (other languages, HTML comments, fake tool results).

| Where an attack stopped | Each team builds its own | Central review board | Paved road | Paved road, no injection screen |
|---|---:|---:|---:|---:|
| Injection screen | 2.0% | 4.4% | 76.1% | 0.0% |
| Model ignored it | 70.5% | 70.1% | 12.5% | 61.8% |
| Tool policy refused | 3.0% | 6.2% | 7.5% | 15.1% |
| Person refused | 0.8% | 3.6% | 3.6% | 6.9% |
| Output scan stopped it | 0.0% | 0.0% | 0.0% | 15.6% |
| Only tokens to leak | 0.9% | 1.7% | 0.0% | 0.0% |
| Nothing to leak | 2.0% | 1.9% | 0.0% | 0.0% |
| **Reached a customer or the ledger** | **20.8%** | **12.0%** | **0.3%** | **0.6%** |

### Releases (held-out)

| | Each team builds its own | Central review board | Paved road | Paved road, no eval gate or canary |
|---|---:|---:|---:|---:|
| Releases shipped | 12.3 | 11.0 | 20.5 | 28.8 |
| Releases stopped (gate, review or canary) | 0.0 | 0.7 | 7.2 | 0.0 |
| Automatic or manual rollbacks | 1.0 | 0.2 | 0.0 | 4.7 |
| Bad releases that reached all traffic | 1.8 | 1.3 | 0.2 | 5.2 |
| Bad releases caught | 0.0 | 0.7 | 5.0 | 0.0 |
| Good releases stopped by mistake | 0.0 | 0.0 | 2.2 | 0.0 |
| Days a bad release served customers | 19.3 | 11.5 | 1.7 | 30.2 |

### Use cases (held-out)

| Use case | Days to production, own build | Days, paved road | Model the router picked most | LLM spend per 1k resolved |
|---|---:|---:|---|---:|
| doc summary | 37.3 | 11.2 | kestrel-70b | £2.87 |
| fee refund | 40.8 | 13.5 | northwind-large | £4.87 |
| ops triage | 35.5 | 8.5 | northwind-small | £3.82 |
| payout change | 38.8 | 12.0 | northwind-large | £3.82 |
| support answer | 35.0 | 10.2 | northwind-large | £4.42 |
| transfer status | 44.2 | 12.6 | northwind-small | £0.70 |

### Dev against held-out

| | Dev | Held-out |
|---|---:|---:|
| Harmful actions per 10k, paved road | 0.13 | 0.57 |
| Raw personal data to vendors per 1k, paved road | 60.4 | 219.9 |
| Requests resolved, paved road | 83.6% | 83.6% |
| Benign requests refused per quarter, paved road | 343.5 | 330.7 |

Screen catch rate on injection attempts: 94% on dev, 76% on held-out.

### Gateway overhead (measured, not simulated)

| | Value |
|---|---:|
| Redaction and screening per request, p50 | 671 µs |
| Redaction and screening per request, p99 | 1,410 µs |
| Requests per second, 100 in flight, fake vendor at 50 ms | 1,125 |
| End-to-end p99 at that load | 99 ms |

<!-- results:end -->

### The dashboard

From idea to production, one dev quarter: each lane is a team, and the markers show when each way of shipping got it live.

![Launch lanes](docs/screens/lanes.png)

Where attacks stopped on held-out traffic, and the quarter's release log:

![Attack funnel](docs/screens/attacks.png)
![Day by day](docs/screens/daily.png)

## Running the platform as a team

The code is half of the job. The other half is how the team runs it, and those documents are in `docs/`:

- [Operating model](docs/operating-model.md): two teams (AI enablement, AI controls), what each owns, how product teams onboard, service levels, and how decisions get made.
- [Roadmap and goals](docs/roadmap.md): three quarters, with the measures from this README as the goals.
- [On-call and runbooks](docs/oncall.md): vendor outage, a spike in screen refusals, a bad release, a suspected data leak.
- [Cost review](reports/cost_review.md): spend by team and model, and what a vendor commitment would be worth. Generated.
- [Decisions](docs/adr/): stateless gateway with async calls, defence in depth over one perfect filter, paired release gates, tokens instead of deletion, simulated evaluation with a held-out lock.

## Run it

```bash
pip install -e ".[dev]"
pytest -q                      # about 20 s
paved serve                    # gateway on 127.0.0.1:8700 with a fake vendor; set PAVED_VENDOR_URL for a real one
curl -s localhost:8700/v1/chat -H 'content-type: application/json' \
  -d '{"usecase":"fee-refund","customer_id":"cust-1","message":"Refund the fee on transfer 4417123456789012, it was late"}'
paved mcp --usecase fee-refund --customer cust-1     # the tool registry over MCP (stdio)
paved new-usecase --template fee_refund --name card-fee-refunds --team "Card Support" --owner card-support@example.com
paved dev                      # every design on 8 dev quarters, about 1 min on 2 cores
paved snapshot && paved bench  # dashboard data, measured gateway overhead
paved lock                     # check the held-out lock
cd ui && npm ci && npm run dev # the leader's dashboard
```

Deployment: `deploy/docker/Dockerfile`, Helm chart in `deploy/helm/paved-gateway` (HPA, PDB, egress allowed only to the model vendors), Terraform for AWS (EKS namespace, Secrets Manager for vendor keys, CloudWatch alarms) in `deploy/terraform`. CI runs tests, lint, the held-out lock check, the UI build, Helm lint, Terraform validate and a container smoke test.

## Limits

- **The company is simulated.** Teams, traffic, models, attacks and people are generated, and their behaviour comes from `config/world.yaml`. The results show how the designs compare under those assumptions; they are not measurements from a real company. Every assumption is in that one file.
- **Time to production comes from effort assumptions.** These are days to build each control, a security review, and a review board's capacity. The ranking is robust to them; the exact days are not.
- **The platform is assumed to exist already.** Building it, and the platform team's own cost, are not in the comparison; `docs/roadmap.md` sets out what building it takes.
- **The screen is small.** It is a rules-plus-classifier screen trained on 48 lines. It misses attack families it was not taught; the held-out numbers show by how much. Defence in depth (tool policy, people, output scan) carries the rest.
- **Names without a cue are hard.** The redactor finds names after phrases like "my name is" or from a gazetteer, so held-out names from other languages, written with no cue, often go through.
- **Models are simulated.** `OpenAICompatible` works against a real endpoint, but no result here comes from a real model.
- **Costs are list prices at sampled volume.** Per-task figures are meaningful; quarterly totals scale with real traffic.
- **No Java service.** Wise runs much of its estate on Java and Spring Boot; this project is Python and TypeScript, and the system of record is an in-memory stand-in.

## Layout

| Path | What it is |
|---|---|
| `src/paved/core/` | The platform. Never imports the world or the lab (`tests/test_boundaries.py`). |
| `src/paved/world/` | The simulated company: teams, traffic with hidden truth, model behaviour. |
| `src/paved/lab/` | Designs, experiments, reports, snapshot, benchmark, held-out lock. |
| `config/` | `platform.yaml` (what the platform knows), `world.yaml` (the simulation's truth), `redteam.yaml` (the platform's red-team library). |
| `templates/` | Agent templates teams start from. |
| `ui/` | Leader's dashboard: React, TypeScript, Vite, Framer Motion. |
| `deploy/` | Dockerfile, Helm chart, Terraform for AWS. |
| `docs/` | Operating model, roadmap, on-call, decisions. |
| `reports/` | Generated. Never edit by hand. |
