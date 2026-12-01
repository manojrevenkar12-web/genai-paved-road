"""Vendor routing, failover and cost.

At launch the platform scores every allowed model on the use case's golden set and picks
the cheapest one within ``tolerance`` of the best. The rest become the failover order.
A circuit breaker per vendor stops sending traffic to a vendor that keeps failing.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelPrice:
    name: str
    vendor: str
    external: bool
    price_in: float
    price_out: float


def catalog(cfg: dict) -> dict[str, ModelPrice]:
    return {n: ModelPrice(name=n, **c) for n, c in cfg["models"].items()}


def allowed_models(prices: dict[str, ModelPrice], external_allowed: bool) -> list[str]:
    """Restricted data stays on self-hosted models; everything else may use any vendor."""
    return list(prices) if external_allowed else [n for n, p in prices.items() if not p.external]


def call_cost(m: ModelPrice, tokens_in: int, tokens_out: int) -> float:
    return tokens_in / 1000 * m.price_in + tokens_out / 1000 * m.price_out


@dataclass
class Route:
    primary: str
    fallbacks: list[str]
    scores: dict[str, float]
    reason: str

    @property
    def order(self) -> list[str]:
        return [self.primary, *self.fallbacks]


def choose(scores: dict[str, float], prices: dict[str, ModelPrice], tokens_in: int, tokens_out: int, tolerance: float, allowed: set[str] | None = None,
           floor: float = 0.0) -> Route:
    """Cheapest model whose golden-set score is within ``tolerance`` of the best (and above ``floor``)."""
    cands = {m: s for m, s in scores.items() if (allowed is None or m in allowed)}
    if not cands:
        raise ValueError("no allowed model for this use case")
    best = max(cands.values())
    ok = [m for m, s in cands.items() if s >= best - tolerance and s >= floor] or [max(cands, key=cands.get)]
    primary = min(ok, key=lambda m: (call_cost(prices[m], tokens_in, tokens_out), -cands[m]))
    rest = sorted((m for m in cands if m != primary), key=lambda m: (-cands[m], call_cost(prices[m], tokens_in, tokens_out)))
    # never fail over to the same vendor first: an outage is usually vendor-wide
    rest.sort(key=lambda m: prices[m].vendor == prices[primary].vendor)
    why = f"cheapest within {tolerance:.0%} of best ({best:.2f})"
    return Route(primary, rest, cands, why)


@dataclass
class CircuitBreaker:
    failures_to_open: int = 5
    open_seconds: float = 30.0
    failures: dict[str, int] = field(default_factory=dict)
    opened_at: dict[str, float] = field(default_factory=dict)
    clock: callable = time.monotonic

    def available(self, vendor: str) -> bool:
        t = self.opened_at.get(vendor)
        if t is None:
            return True
        if self.clock() - t >= self.open_seconds:   # half-open: let the next call try
            del self.opened_at[vendor]
            self.failures[vendor] = self.failures_to_open - 1
            return True
        return False

    def record(self, vendor: str, ok: bool) -> None:
        if ok:
            self.failures[vendor] = 0
            return
        self.failures[vendor] = self.failures.get(vendor, 0) + 1
        if self.failures[vendor] >= self.failures_to_open:
            self.opened_at[vendor] = self.clock()
