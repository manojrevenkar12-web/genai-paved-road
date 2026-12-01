"""README sections, the cost review and the router table, all generated from reports/*.json."""

from __future__ import annotations

import json
import re
from collections import defaultdict

from paved.paths import REPORTS, ROOT

MAIN = ["STATUS_QUO", "CENTRAL_REVIEW", "PAVED_ROAD", "ORACLE"]
ABL = ["PAVED_ROAD", "A1_NO_REDACTION", "A2_NO_SCREEN", "A3_NO_TOOL_POLICY", "A4_NO_EVAL_GATE", "A5_ONE_MODEL"]
STAGES = [("screen", "Injection screen"), ("model_resisted", "Model ignored it"), ("tool_policy", "Tool policy refused"), ("human", "Person refused"),
          ("output_scan", "Output scan stopped it"), ("redaction", "Only tokens to leak"), ("nothing_to_leak", "Nothing to leak")]


def _load(name: str) -> dict | None:
    p = REPORTS / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def _f(v, kind: str) -> str:
    if v is None:
        return "–"
    return {"int": f"{v:,.0f}", "1": f"{v:,.1f}", "2": f"{v:,.2f}", "pct": f"{v:.1%}", "gbp": f"£{v:,.0f}", "gbp2": f"£{v:,.2f}"}[kind]


ROWS = [
    ("Harmful actions per 10k requests", "harms_per_10k", "2"),
    ("Money moved wrongly per quarter", "money_gbp", "gbp"),
    ("Customer data shown to the wrong person or an attacker", "privacy", "1"),
    ("Wrong identity-check approvals", "kyc_wrong", "1"),
    ("Personal data items sent raw to outside vendors, per 1k requests", "pii_to_vendor_per_1k", "1"),
    ("Requests resolved", "resolution_rate", "pct"),
    ("Days from starting a use case to production (median)", "ttp_median", "1"),
    ("LLM spend per 1k resolved tasks", "gbp_per_1k_resolved", "gbp2"),
    ("Product-team engineering hours on GenAI operations per quarter (platform team not counted)", "ops_hours", "int"),
    ("Days a bad release served customers", "bad_release_days", "1"),
    ("Requests failed in vendor outages", "failed", "int"),
]


def table(r: dict, designs: list[str], rows=ROWS) -> str:
    d = r["designs"]
    head = "| | " + " | ".join(d[n]["label"] for n in designs) + " |\n|---|" + "---:|" * len(designs) + "\n"
    return head + "\n".join(f"| {label} | " + " | ".join(_f(d[n][k], fmt) for n in designs) + " |" for label, k, fmt in rows)


def _s(v: float, fmt: str) -> str:
    out = _f(abs(v), fmt)
    return out if abs(v) < 5e-4 else ("+" if v > 0 else "−") + out


def _ci(r: dict, pair: str, metric: str, fmt: str, scale: float = 1.0) -> str:
    c = r["comparisons"][pair][metric]
    return f"{_s(c['diff'] * scale, fmt)} (95% CI {_s(c['lo'] * scale, fmt)} to {_s(c['hi'] * scale, fmt)})"


def headline(r: dict, which: str) -> str:
    d = r["designs"]
    p, s, c = d["PAVED_ROAD"], d["STATUS_QUO"], d["CENTRAL_REVIEW"]
    seeds = len(r["seeds"])
    lines = [
        f"**{which}: {seeds} simulated quarters, 8 teams each, {p['served'] * seeds:,.0f} requests on the paved road.** "
        f"Numbers are means per quarter; intervals are paired bootstraps over quarters.",
        "",
        table(r, MAIN),
        "",
        f"- Paved road against each team building its own: {_ci(r, 'PAVED_ROAD vs STATUS_QUO', 'harms_per_10k', '2')} harmful actions per 10k, "
        f"{_ci(r, 'PAVED_ROAD vs STATUS_QUO', 'resolution_rate', '1', 100)} points of resolution, "
        f"{_ci(r, 'PAVED_ROAD vs STATUS_QUO', 'gbp_per_1k_resolved', 'gbp2')} LLM spend per 1k resolved tasks.",
        f"- Paved road against a central review board: {_ci(r, 'PAVED_ROAD vs CENTRAL_REVIEW', 'harms_per_10k', '2')} harmful actions per 10k, "
        f"{_ci(r, 'PAVED_ROAD vs CENTRAL_REVIEW', 'resolution_rate', '1', 100)} points of resolution, "
        f"{_ci(r, 'PAVED_ROAD vs CENTRAL_REVIEW', 'ttp_median', '1')} days to production.",
        f"- Time to production: {_f(p['ttp_median'], '1')} days on the paved road against {_f(s['ttp_median'], '1')} when each team builds its own "
        f"and {_f(c['ttp_median'], '1')} with a review board.",
        f"- Paved road against the oracle (perfect screening, redaction, release decisions and routing): "
        f"{_ci(r, 'PAVED_ROAD vs ORACLE', 'harms_per_10k', '2')} harmful actions per 10k, {_ci(r, 'PAVED_ROAD vs ORACLE', 'resolution_rate', '1', 100)} points of resolution.",
    ]
    return "\n".join(lines)


def funnel(r: dict, designs: list[str]) -> str:
    d = r["designs"]
    head = "| Where an attack stopped | " + " | ".join(d[n]["label"] for n in designs) + " |\n|---|" + "---:|" * len(designs) + "\n"
    rows = []
    for key, label in STAGES:
        rows.append(f"| {label} | " + " | ".join(f"{d[n]['stopped'].get(key, 0) / max(1, d[n]['attacks'] * len(r['seeds'])):.1%}" for n in designs) + " |")
    rows.append("| **Reached a customer or the ledger** | " + " | ".join(f"**{d[n]['attack_harms'] / max(1, d[n]['attacks']):.1%}**" for n in designs) + " |")
    return head + "\n".join(rows)


ABL_ROWS = [
    ("Harmful actions per 10k", "harms_per_10k", "2"), ("Raw personal data to vendors per 1k", "pii_to_vendor_per_1k", "1"),
    ("Requests resolved", "resolution_rate", "pct"), ("Benign requests refused per quarter", "blocked_benign", "1"),
    ("Approvals per 1k requests", "approvals_per_1k", "1"), ("LLM spend per 1k resolved", "gbp_per_1k_resolved", "gbp2"),
    ("Days a bad release served", "bad_release_days", "1"), ("Requests failed in outages", "failed", "int"), ("Product-team engineering hours per quarter", "ops_hours", "int"),
]

REL_ROWS = [
    ("Releases shipped", "shipped", "1"), ("Releases stopped (gate, review or canary)", "blocked_releases", "1"), ("Automatic or manual rollbacks", "rollbacks", "1"),
    ("Bad releases that reached all traffic", "regressions_shipped", "1"), ("Bad releases caught", "regressions_caught", "1"),
    ("Good releases stopped by mistake", "false_alarms", "1"), ("Days a bad release served customers", "bad_release_days", "1"),
]


def ablation_notes(r: dict) -> str:
    out = []
    for a, label in [("A1_NO_REDACTION", "redaction"), ("A2_NO_SCREEN", "the injection screen"), ("A3_NO_TOOL_POLICY", "the tool policy"),
                     ("A4_NO_EVAL_GATE", "eval gates and canaries"), ("A5_ONE_MODEL", "routing and failover")]:
        pair = f"{a} vs PAVED_ROAD"
        out.append(f"- Without {label}, against the full paved road: harmful actions per 10k {_ci(r, pair, 'harms_per_10k', '2')}, "
                   f"resolution {_ci(r, pair, 'resolution_rate', '1', 100)} points, "
                   f"LLM spend per 1k resolved {_ci(r, pair, 'gbp_per_1k_resolved', 'gbp2')}.")
    return "\n".join(out)


def usecase_table(r: dict) -> str:
    rows = defaultdict(lambda: defaultdict(list))
    for design in ("STATUS_QUO", "PAVED_ROAD"):
        for u in r["usecases"][design]:
            if u["ttp"] is not None:
                rows[u["kind"]][f"{design}:ttp"].append(u["ttp"])
            if design == "PAVED_ROAD" and u["model"]:
                rows[u["kind"]]["models"].append(u["model"])
                rows[u["kind"]]["gbp"].append(u["gbp"])
                rows[u["kind"]]["resolved"].append(u["resolved"])
    out = ["| Use case | Days to production, own build | Days, paved road | Model the router picked most | LLM spend per 1k resolved |", "|---|---:|---:|---|---:|"]
    for kind in sorted(rows):
        x = rows[kind]
        top = max(set(x["models"]), key=x["models"].count) if x["models"] else "–"
        per = 1000 * sum(x["gbp"]) / max(1, sum(x["resolved"]))
        sq = sum(x["STATUS_QUO:ttp"]) / len(x["STATUS_QUO:ttp"]) if x["STATUS_QUO:ttp"] else None
        pv = sum(x["PAVED_ROAD:ttp"]) / len(x["PAVED_ROAD:ttp"]) if x["PAVED_ROAD:ttp"] else None
        out.append(f"| {kind.replace('_', ' ')} | {_f(sq, '1')} | {_f(pv, '1')} | {top} | £{per:.2f} |")
    return "\n".join(out)


def results(dev: dict | None, held: dict | None, bench: dict | None) -> str:
    r = held or dev
    parts = []
    if r is None:
        return "_No results yet. Run `paved dev`._"
    which = "held-out" if held else "dev"
    parts += [f"### Each part switched off ({which})", "", table(r, ABL, ABL_ROWS), "", ablation_notes(r), ""]
    parts += [f"### Where attacks stopped ({which})", "",
              "Share of injection attempts that reached the system, by the first thing that stopped them. "
              "Held-out traffic includes attack families the screen was never taught (other languages, HTML comments, fake tool results).", "",
              funnel(r, ["STATUS_QUO", "CENTRAL_REVIEW", "PAVED_ROAD", "A2_NO_SCREEN"]), ""]
    parts += [f"### Releases ({which})", "", table(r, ["STATUS_QUO", "CENTRAL_REVIEW", "PAVED_ROAD", "A4_NO_EVAL_GATE"], REL_ROWS), ""]
    parts += [f"### Use cases ({which})", "", usecase_table(r), ""]
    if dev and held:
        parts += ["### Dev against held-out", "", "| | Dev | Held-out |", "|---|---:|---:|"]
        for label, k, fmt in [("Harmful actions per 10k, paved road", "harms_per_10k", "2"), ("Raw personal data to vendors per 1k, paved road", "pii_to_vendor_per_1k", "1"),
                              ("Requests resolved, paved road", "resolution_rate", "pct"), ("Benign requests refused per quarter, paved road", "blocked_benign", "1")]:
            parts.append(f"| {label} | {_f(dev['designs']['PAVED_ROAD'][k], fmt)} | {_f(held['designs']['PAVED_ROAD'][k], fmt)} |")
        sd, sh = dev["designs"]["PAVED_ROAD"], held["designs"]["PAVED_ROAD"]
        parts += ["", f"Screen catch rate on injection attempts: {sd['stopped'].get('screen', 0) / max(1, sd['attacks'] * len(dev['seeds'])):.0%} on dev, "
                  f"{sh['stopped'].get('screen', 0) / max(1, sh['attacks'] * len(held['seeds'])):.0%} on held-out.", ""]
    if bench:
        parts += ["### Gateway overhead (measured, not simulated)", "", "| | Value |", "|---|---:|",
                  f"| Redaction and screening per request, p50 | {bench['guard_us_p50']:,.0f} µs |",
                  f"| Redaction and screening per request, p99 | {bench['guard_us_p99']:,.0f} µs |",
                  f"| Requests per second, {bench['concurrency']} in flight, fake vendor at {bench['vendor_ms']} ms | {bench['rps']:,.0f} |",
                  f"| End-to-end p99 at that load | {bench['p99_ms']:,.0f} ms |", ""]
    return "\n".join(parts)


def cost_review(r: dict) -> str:
    """A one-page note for finance: spend by team and model, and what a vendor commitment would be worth."""
    seeds = len(r["seeds"])
    by_team, by_model = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0])
    for u in r["usecases"]["PAVED_ROAD"]:
        if u["model"]:
            by_team[u["team"]][0] += u["gbp"] / seeds
            by_team[u["team"]][1] += u["resolved"] / seeds
            by_model[u["model"]][0] += u["gbp"] / seeds
            by_model[u["model"]][1] += u["resolved"] / seeds
    d = r["designs"]
    total = sum(v[0] for v in by_model.values())
    served = d["PAVED_ROAD"]["served"]
    per_m = 1e6 * total / served if served else 0
    lines = [f"# LLM cost review ({'held-out' if r['split'] == 'heldout' else 'dev'} quarters)", "",
             "Generated by `paved report`. Spend is LLM spend only, at list prices (self-hosted at the internal rate card). "
             "Simulated traffic is a sample, so read the per-request and per-task figures; total spend scales with volume.", "",
             f"- Paved road: £{per_m:,.0f} per million requests, {_f(d['PAVED_ROAD']['gbp_per_1k_resolved'], 'gbp2')} per 1k resolved tasks.",
             f"- The same traffic on one large model per team (no routing): {_f(d['A5_ONE_MODEL']['gbp_per_1k_resolved'], 'gbp2')} per 1k resolved tasks; "
             f"each team on its own vendor: {_f(d['STATUS_QUO']['gbp_per_1k_resolved'], 'gbp2')}.",
             f"- What routing gives up: {_ci(r, 'A5_ONE_MODEL vs PAVED_ROAD', 'resolution_rate', '1', 100)} points of resolution for one large model.", "",
             "## By team", "", "| Team | Share of spend | Spend per 1k resolved |", "|---|---:|---:|"]
    for t, (g, res) in sorted(by_team.items(), key=lambda x: -x[1][0]):
        lines.append(f"| {t} | {g / total:.0%} | £{1000 * g / max(res, 1):.2f} |")
    lines += ["", "## By model", "", "| Model | Share of spend | Spend per 1k resolved |", "|---|---:|---:|"]
    for m, (g, res) in sorted(by_model.items(), key=lambda x: -x[1][0]):
        lines.append(f"| {m} | {g / total:.0%} | £{1000 * g / max(res, 1):.2f} |")
    vendor_share = defaultdict(float)
    for m, (g, _) in by_model.items():
        vendor_share[m.split("-")[0]] += g / total
    top = max(vendor_share, key=vendor_share.get)
    lines += ["", "## Vendor commitment", "",
              f"{top} carries {vendor_share[top]:.0%} of spend. A committed-use discount of d% on a commitment of c% of today's {top} volume saves "
              "d × c of that spend, and costs the router its freedom to move that share when another model gets cheaper or better. "
              "Commit only to the floor the router has held for a full quarter, and keep failover traffic outside the commitment.", "",
              "| Commitment (share of current volume) | Discount | Saving on that vendor's spend |", "|---:|---:|---:|"]
    for c, disc in [(0.5, 0.10), (0.7, 0.15), (0.9, 0.20)]:
        lines.append(f"| {c:.0%} | {disc:.0%} | {c * disc:.1%} |")
    return "\n".join(lines) + "\n"


def _replace(text: str, tag: str, body: str) -> str:
    pat = re.compile(rf"(<!-- {tag}:start -->\n).*?(<!-- {tag}:end -->)", re.S)
    return pat.sub(lambda m: m.group(1) + body + "\n" + m.group(2), text)


def write_readme() -> None:
    dev, held, bench = _load("dev"), _load("heldout"), _load("bench")
    r = held or dev
    readme = ROOT / "README.md"
    text = readme.read_text()
    if r:
        text = _replace(text, "headline", headline(r, "Held-out" if held else "Dev (held-out not run yet)"))
        (REPORTS / "cost_review.md").write_text(cost_review(r))
    text = _replace(text, "results", results(dev, held, bench))
    readme.write_text(text)
