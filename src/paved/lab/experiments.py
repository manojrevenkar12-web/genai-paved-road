"""Every design on every seed of a split, then paired comparisons across seeds."""

from __future__ import annotations

import multiprocessing as mp

import numpy as np

from paved.lab.designs import DESIGNS
from paved.lab.run import prepare, run_design
from paved.world.company import world_config

METRICS = ["harms_per_10k", "harms", "money_count", "money_gbp", "privacy", "kyc_wrong", "pii_to_vendor_per_1k", "resolution_rate", "ttp_median",
           "gbp_per_1k_resolved", "ops_hours", "bad_release_days", "approvals_per_1k", "failed", "served", "resolved", "attacks", "attack_harms", "blocked_benign",
           "shipped", "blocked_releases", "rollbacks", "regressions_shipped", "regressions_caught", "false_alarms", "vendor_gbp", "live_usecases"]
PAIRS = [("PAVED_ROAD", "STATUS_QUO"), ("PAVED_ROAD", "CENTRAL_REVIEW"), ("PAVED_ROAD", "ORACLE"), ("A1_NO_REDACTION", "PAVED_ROAD"), ("A2_NO_SCREEN", "PAVED_ROAD"),
         ("A3_NO_TOOL_POLICY", "PAVED_ROAD"), ("A4_NO_EVAL_GATE", "PAVED_ROAD"), ("A5_ONE_MODEL", "PAVED_ROAD")]


def _one(args) -> dict:
    split, seed = args
    prep = prepare(seed, split)
    return {"seed": seed, "runs": [run_design(prep, d) for d in DESIGNS]}


def paired_ci(a: list[float], b: list[float], n: int = 5000, seed: int = 7) -> dict:
    d = np.array(a, dtype=float) - np.array(b, dtype=float)
    rng = np.random.default_rng(seed)
    boots = d[rng.integers(0, len(d), (n, len(d)))].mean(axis=1)
    return {"diff": float(d.mean()), "lo": float(np.percentile(boots, 2.5)), "hi": float(np.percentile(boots, 97.5))}


def summarise(split: str, worlds: list[dict]) -> dict:
    designs = {}
    for d in DESIGNS:
        rows = [next(r for r in w["runs"] if r["design"] == d.name) for w in worlds]
        designs[d.name] = {"label": d.label, **{m: float(np.mean([r[m] for r in rows])) for m in METRICS},
                           "stopped": {k: int(sum(r["stopped"].get(k, 0) for r in rows)) for k in sorted({k for r in rows for k in r["stopped"]})},
                           "per_seed": {m: [r[m] for r in rows] for m in METRICS}}
    comps = {}
    for a, b in PAIRS:
        comps[f"{a} vs {b}"] = {m: paired_ci(designs[a]["per_seed"][m], designs[b]["per_seed"][m]) for m in METRICS}
    usecases = {d: [u | {"seed": w["seed"]} for w in worlds for r in w["runs"] if r["design"] == d for u in r["usecases"]]
                for d in ("STATUS_QUO", "CENTRAL_REVIEW", "PAVED_ROAD")}
    return {"split": split, "seeds": [w["seed"] for w in worlds], "designs": designs, "comparisons": comps, "usecases": usecases}


def run_split(split: str, procs: int = 2, log=print) -> dict:
    seeds = world_config()["splits"][split]["seeds"]
    worlds = []
    with mp.get_context("fork").Pool(procs) as pool:
        for w in pool.imap(_one, [(split, s) for s in seeds]):
            log(f"[{split}] seed {w['seed']} done")
            worlds.append(w)
    return summarise(split, worlds)
