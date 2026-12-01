# SKILLS.md

Repeatable tasks in this repository.

## Onboard a team's use case
1. `paved new-usecase --template <kind> --name <slug> --team "<Team>" --owner <email>`.
2. Read the derived controls it prints; the tier is not negotiable, the budget is.
3. Build the golden set to the tier's `golden_min`; the first release goes through the gate against the template baseline.

## Add a tool to the registry
1. Declare it in `config/platform.yaml` with scope, customer binding, money flags, limits and approval rule.
2. Add its schema to `core/vendors.py` and an MCP function in `core/mcp_server.py`.
3. Test allow, deny and hold paths in `tests/test_tools.py`.

## Investigate a spike in screen refusals
1. `GET /metrics` for `paved_blocked_total`; compare with the week before.
2. Sample refused messages (redacted) and label them; true lookalikes go into `config/redteam.yaml` under `benign`.
3. Re-run `pytest tests/test_screen.py`, then `paved dev`, and check benign refusals and the attack funnel before shipping.

## Re-run the study
`paved dev`, then `paved snapshot && paved bench && paved report`. Held-out is never re-run; a new study needs new held-out seeds.

## Refresh dashboard screenshots
`cd ui && npm run build && npx vite preview`, then screenshot into `docs/screens/`.
