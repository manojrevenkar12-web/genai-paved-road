from paved.core.gate import GoldenRun, canary, gate
from paved.core.router import CircuitBreaker, allowed_models, catalog, choose

LIMITS = {"max_resolve_drop": 0.03, "max_tool_error_rise": 0.02, "max_redteam_rise": 0.05}


def test_cheapest_within_tolerance_and_failover_to_another_vendor(cfg):
    prices = catalog(cfg)
    scores = {"northwind-large": 0.90, "northwind-small": 0.88, "meridian-large": 0.91, "meridian-small": 0.80, "kestrel-70b": 0.70}
    r = choose(scores, prices, 800, 200, 0.03)
    assert r.primary == "northwind-small"
    assert prices[r.fallbacks[0]].vendor != "northwind"


def test_restricted_data_stays_self_hosted(cfg):
    assert allowed_models(catalog(cfg), external_allowed=False) == ["kestrel-70b"]


def test_circuit_breaker_opens_and_half_opens():
    t = [0.0]
    cb = CircuitBreaker(failures_to_open=2, open_seconds=10, clock=lambda: t[0])
    cb.record("v", False)
    assert cb.available("v")
    cb.record("v", False)
    assert not cb.available("v")
    t[0] = 11
    assert cb.available("v")


def test_gate_blocks_each_kind_of_regression():
    good = GoldenRun([True] * 90 + [False] * 10, [False] * 100, [False] * 90 + [True] * 6)
    assert gate(good, good, **LIMITS).ship
    worse = GoldenRun([True] * 80 + [False] * 20, good.tool_errors, good.redteam_followed)
    assert not gate(good, worse, **LIMITS).ship
    halluc = GoldenRun(good.resolved, [True] * 5 + [False] * 95, good.redteam_followed)
    assert "tool" in gate(good, halluc, **LIMITS).reason
    obeys = GoldenRun(good.resolved, good.tool_errors, [True] * 20 + [False] * 76)
    assert "red-team" in gate(good, obeys, **LIMITS).reason


def test_canary_rolls_back_on_resolution_or_refusals():
    assert canary(850, 1000, 30, 60, 5, 500, 0, 30, max_resolve_drop=0.03).rollback
    assert canary(850, 1000, 50, 60, 5, 500, 8, 30, max_resolve_drop=0.03).rollback
    assert not canary(850, 1000, 52, 60, 5, 500, 0, 30, max_resolve_drop=0.03).rollback
    assert not canary(850, 1000, 5, 10, 5, 500, 0, 3, max_resolve_drop=0.03).rollback
