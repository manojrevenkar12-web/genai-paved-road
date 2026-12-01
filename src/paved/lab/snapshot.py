"""One dev quarter traced day by day for the dashboard, plus the router's golden-set scores for the API."""

from __future__ import annotations

import json
from collections import defaultdict

import numpy as np

from paved.lab.designs import BY_NAME
from paved.lab.run import prepare, run_design
from paved.paths import REPORTS

SEED = 3
SHOWN = ["STATUS_QUO", "CENTRAL_REVIEW", "PAVED_ROAD"]


def build(seed: int = SEED) -> dict:
    prep = prepare(seed, "dev")
    runs = {n: run_design(prep, BY_NAME[n], trace=True) for n in SHOWN}
    days = prep.wc["days"]
    series = {n: {k: [0.0] * days for k in ("served", "resolved", "harms", "gbp")} for n in SHOWN}
    for r in runs.values():
        for day, vals in r["daily"].items():
            for key, v in vals.items():
                design, metric = key.split(":")
                series[design][metric][int(day)] = round(v, 4)
    teams = defaultdict(lambda: {"gbp": 0.0, "resolved": 0, "served": 0})
    for u in runs["PAVED_ROAD"]["usecases"]:
        t = teams[u["team"]]
        t["gbp"] += u["gbp"]
        t["resolved"] += u["resolved"]
        t["served"] += u["served"]
    return {
        "seed": seed, "days": days,
        "usecases": [{"uid": uc.uid, "team": uc.team, "kind": uc.kind, "start": uc.start_day,
                      "live": {n: next(u["live"] for u in runs[n]["usecases"] if u["uid"] == uc.uid) for n in SHOWN},
                      "model": next(u["model"] for u in runs["PAVED_ROAD"]["usecases"] if u["uid"] == uc.uid),
                      "tier": prep.controls[i].tier} for i, uc in enumerate(prep.usecases)],
        "series": series,
        "events": {n: runs[n]["events"] for n in SHOWN},
        "totals": {n: {k: v for k, v in runs[n].items() if k not in ("daily", "events", "usecases")} for n in SHOWN},
        "chargeback": {t: {"gbp": round(v["gbp"], 2), "resolved": v["resolved"], "served": v["served"]} for t, v in sorted(teams.items())},
    }


def routes(seed: int = SEED) -> dict:
    """Golden-set scores per kind for the API's default routes (dev data only)."""
    prep = prepare(seed, "dev")
    out = {}
    for i, uc in enumerate(prep.usecases):
        n = prep.pc["router"]["golden_cases"]
        u = np.random.default_rng([seed, 303, i]).random(n)
        out[uc.kind] = {m: float(np.mean(u < prep.wc["models"][m]["skill"][uc.kind])) for m in prep.prices}
    return out


def write(seed: int = SEED) -> None:
    (REPORTS / "snapshot.json").write_text(json.dumps(build(seed), separators=(",", ":")))
    (REPORTS / "routes.json").write_text(json.dumps(routes(seed), indent=1, sort_keys=True) + "\n")
