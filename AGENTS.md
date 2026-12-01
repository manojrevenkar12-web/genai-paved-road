# AGENTS.md

genai-paved-road is a GenAI platform for a regulated money app: one gateway (redaction, injection screen, routing, failover,
output scan, chargeback), a least-privilege tool registry also served over MCP, eval-gated releases with canaries, and
self-serve manifests with templates. A simulated company with hidden truth scores it against teams building their own
controls and against a central review board.

## Layout

| Path | What it is | May import |
|---|---|---|
| `src/paved/core/` | The platform: pii, screen, tools, manifest, router, gate, ledger, gateway, vendors, record, api, mcp_server. | `paved.core`, `paved.paths` |
| `src/paved/world/` | The simulated company: teams and releases, traffic with truth, model behaviour. | `paved.paths` |
| `src/paved/lab/` | Designs, runner, experiments, reports, snapshot, bench, held-out lock. | everything |
| `config/world.yaml` | The simulation's truth. Read only by `world/` and `lab/`. | |
| `config/platform.yaml` | Everything the platform knows: prices, thresholds, tools, data policy, risk tiers. | |
| `config/redteam.yaml` | The platform team's own red-team library. The screen trains on it; it is never sampled from traffic. | |
| `templates/` | Agent templates. A manifest starts from one. | |
| `ui/` | React + TypeScript + Vite + Framer Motion dashboard over `reports/`. | |
| `deploy/` | Dockerfile, Helm chart, Terraform (AWS). | |
| `reports/` | Generated. Never edit by hand. | |

## Invariants

1. `paved.core` never imports `paved.world` or `paved.lab` and never reads `world.yaml` (`tests/test_boundaries.py`).
2. The model reads, code decides: every tool call goes through `ToolRegistry.authorize`; limits come from the system of record, not the prompt.
3. Raw personal data in a `customer` or `restricted` class never reaches an external vendor unredacted; `restricted` data stays self-hosted.
4. Teams never pick their own risk tier; `derive_controls` does.
5. A new agent version reaches all traffic only after the paired gate and a canary.
6. Every design runs on the same company, traffic, releases and random numbers; a design is the platform with parts switched off.
7. Held-out runs once (`paved heldout`); `reports/heldout.lock` freezes the report and the decision code. CI checks it with the standard library only.
8. README numbers come from `paved report`. Never type a result into the README.

## Commands

```bash
pip install -e ".[dev]"
pytest -q                  # about 20 s
ruff check src tests
paved dev                  # about 1 min on 2 cores
paved snapshot && paved bench && paved report
paved lock
paved serve                # 127.0.0.1:8700
cd ui && npm ci && npm test && npm run build
```

## Conventions

- Python 3.11+, ruff line length 180, type hints on public functions.
- A new tool: `config/platform.yaml` first, then a schema in `core/vendors.py`, an MCP function in `core/mcp_server.py`, and a test in `tests/test_tools.py`.
- A new attack family: world first (`world/traffic.py`), then decide whether the platform's red-team library should learn it. Never copy world phrasings into the library.
- UI: tokens in `ui/src/theme/`, one folder per feature, loading, error and empty states, motion respects reduced motion.
