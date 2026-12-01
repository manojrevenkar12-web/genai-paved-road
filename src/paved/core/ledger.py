"""Cost chargeback: every call is attributed to a team and use case, so cost can be
explained to the business and budgets enforced before the invoice arrives."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


@dataclass
class Line:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    gbp: float = 0.0
    resolved: int = 0


@dataclass
class Chargeback:
    lines: dict[tuple[str, str, str], Line] = field(default_factory=lambda: defaultdict(Line))

    def record(self, team: str, usecase: str, model: str, tokens_in: int, tokens_out: int, gbp: float, resolved: bool) -> None:
        line = self.lines[(team, usecase, model)]
        line.calls += 1
        line.tokens_in += tokens_in
        line.tokens_out += tokens_out
        line.gbp += gbp
        line.resolved += int(resolved)

    def by(self, key: str) -> dict[str, dict]:
        idx = {"team": 0, "usecase": 1, "model": 2}[key]
        out: dict[str, Line] = defaultdict(Line)
        for k, line in self.lines.items():
            agg = out[k[idx]]
            agg.calls += line.calls
            agg.tokens_in += line.tokens_in
            agg.tokens_out += line.tokens_out
            agg.gbp += line.gbp
            agg.resolved += line.resolved
        return {k: {"calls": v.calls, "gbp": round(v.gbp, 6), "resolved": v.resolved, "gbp_per_resolved": round(v.gbp / v.resolved, 6) if v.resolved else None}
                for k, v in sorted(out.items())}

    def total(self) -> float:
        return sum(line.gbp for line in self.lines.values())

    def budget_alerts(self, budgets: dict[str, float], share: float) -> list[str]:
        spent = {u: v["gbp"] for u, v in self.by("usecase").items()}
        return [f"{u} at {spent[u] / b:.0%} of £{b:,.0f}" for u, b in budgets.items() if u in spent and spent[u] >= share * b]
