# 3. Paired release gates on three checks

**Context.** Agent releases regress in different ways. A prompt edit can lower resolution, make tool arguments wrong, or make the agent obey instructions it should ignore.

**Decision.** A new version runs on the same golden cases as the current one, and the gate compares the two case by case. It checks resolution, wrong tool arguments, and red-team obedience with the guards off. Limits come from the risk tier. Then comes a canary, with one-sided checks on resolution and on refused tool calls.

**Turned down.**
- Absolute thresholds: they block good releases of hard use cases.
- Unpaired comparisons: they need several times the cases for the same power.
- Manual review of every release: it is slow, and it catches about half of bad releases (the central review design).

**Consequences.**
- Some good releases are stopped by mistake; the dashboard counts them.
- A small regression can pass both gate and canary; held-out shows this happens rarely.
