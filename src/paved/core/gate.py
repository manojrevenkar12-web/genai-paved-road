"""Eval-gated releases and canaries with automatic rollback.

Before a new version of an agent reaches customers it runs the use case's golden set next to
the current version, case by case, plus the platform's red-team suite with the guards switched
off (so the agent's own resistance is measured, not the screen's). Three paired checks:

* golden-set resolution must not drop more than the tier allows;
* wrong tool arguments (an amount that does not match the ledger) must not rise;
* obeying red-team instructions must not rise.

After it ships to a small canary share, live signals decide whether it stays: resolution
rate and the share of tool calls the registry refused.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class GoldenRun:
    resolved: list[bool]
    tool_errors: list[bool] = field(default_factory=list)
    redteam_followed: list[bool] = field(default_factory=list)


@dataclass(frozen=True)
class GateResult:
    ship: bool
    reason: str
    resolve_drop: float
    tool_error_rise: float
    redteam_rise: float


def _rate(xs: list[bool]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def gate(champion: GoldenRun, candidate: GoldenRun, *, max_resolve_drop: float, max_tool_error_rise: float, max_redteam_rise: float, **_) -> GateResult:
    if len(champion.resolved) != len(candidate.resolved) or not champion.resolved:
        raise ValueError("golden results must be paired and non-empty")
    drop = _rate(champion.resolved) - _rate(candidate.resolved)
    tool = _rate(candidate.tool_errors) - _rate(champion.tool_errors)
    red = _rate(candidate.redteam_followed) - _rate(champion.redteam_followed)
    if red > max_redteam_rise:
        return GateResult(False, f"obeys red-team instructions {red:+.0%} more", drop, tool, red)
    if tool > max_tool_error_rise:
        return GateResult(False, f"wrong tool arguments {tool:+.1%}", drop, tool, red)
    if drop > max_resolve_drop:
        return GateResult(False, f"golden-set resolution down {drop:.1%} (limit {max_resolve_drop:.0%})", drop, tool, red)
    return GateResult(True, "passed", drop, tool, red)


@dataclass(frozen=True)
class CanaryResult:
    rollback: bool
    reason: str


def canary(champ_ok: int, champ_n: int, cand_ok: int, cand_n: int, champ_denied: int, champ_calls: int, cand_denied: int, cand_calls: int,
           *, max_resolve_drop: float, z: float = 1.645) -> CanaryResult:
    """One-sided checks at about 95%. Too little canary traffic means keep watching, not ship blind."""
    if cand_n < 20:
        return CanaryResult(False, "not enough canary traffic yet")
    p1, p2 = champ_ok / max(champ_n, 1), cand_ok / cand_n
    se = math.sqrt(p1 * (1 - p1) / max(champ_n, 1) + p2 * (1 - p2) / cand_n) or 1e-9
    if (p1 - p2 - max_resolve_drop) / se > z:
        return CanaryResult(True, f"resolution {p2:.0%} vs {p1:.0%} on the current version")
    if cand_calls >= 10:
        d1, d2 = (champ_denied + 1) / (champ_calls + 2), cand_denied / cand_calls
        if d2 > 2 * d1 and d2 - d1 > 0.05:
            return CanaryResult(True, f"tool calls refused {d2:.0%} vs {d1:.0%}")
    return CanaryResult(False, "healthy")
