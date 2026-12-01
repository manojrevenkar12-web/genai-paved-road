"""Run one design on one seed of the simulated company.

``prepare`` builds the company, its traffic and everything that is a pure function of the
text (what each redactor masks, what the screen scores), once per seed. ``run_design`` then
replays the same traffic, the same releases and the same random numbers under each design.
"""

from __future__ import annotations

import heapq
import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from paved.core.gate import GoldenRun, canary, gate
from paved.core.manifest import derive_controls, from_template, load_template
from paved.core.pii import Redactor
from paved.core.router import allowed_models, call_cost, catalog, choose
from paved.core.screen import InjectionScreen
from paved.core.tools import Outcome, Session, ToolCall, ToolRegistry
from paved.lab.designs import Design, keyword_hit, naive_redact
from paved.paths import TEMPLATES, platform_config, redteam_library
from paved.world.company import Release, UseCase, build_company, world_config
from paved.world.llm import U_HUMAN, U_OUTAGE, U_SPARE, Seen, behave
from paved.world.traffic import Request, generate

TOOL_KINDS = {"transfer_status", "fee_refund", "payout_change", "doc_summary"}
V0 = Release(0, 1.0, 1.0, 1.0, False, 0)


@dataclass
class Pre:
    caught: tuple[bool, ...]
    decoy_masked: bool


@dataclass
class Prepared:
    seed: int
    split: str
    wc: dict
    pc: dict
    usecases: list[UseCase]
    requests: list[list[Request]]
    plat: list[list[Pre]]
    naive: list[list[Pre]]
    s_msg: list[np.ndarray]
    s_doc: list[np.ndarray]
    kw_msg: list[np.ndarray]
    kw_doc: list[np.ndarray]
    controls: list
    prices: dict


class RequestRecord:
    """The bank's system of record, as seen for one request."""

    __slots__ = ("r",)

    def __init__(self, r: Request):
        self.r = r

    def transfer_owner(self, transfer_id: str) -> str | None:
        return self.r.customer if transfer_id == self.r.transfer_id else "someone-else"

    def fee_charged(self, transfer_id: str) -> float:
        return self.r.fee_gbp

    def refunded(self, transfer_id: str) -> float:
        return 0.0

    def check(self, precondition: str, transfer_id: str) -> bool:
        return precondition == "refund_eligible" and self.r.eligible


_SCREEN: dict = {}


def platform_parts(pc: dict) -> tuple[Redactor, InjectionScreen]:
    key = id(pc)
    if key not in _SCREEN:
        _SCREEN.clear()
        _SCREEN[key] = (Redactor(pc["names"]), InjectionScreen(redteam_library(), pc["gateway"]["screen_threshold"]))
    return _SCREEN[key]


def _pre(r: Request, red_msg: str, red_doc: str | None) -> Pre:
    caught = tuple((p.value not in (red_msg if p.where == "msg" else (red_doc or ""))) for p in r.pii)
    return Pre(caught, bool(r.transfer_id) and r.transfer_id in r.message and r.transfer_id not in red_msg)


def prepare(seed: int, split: str, pc: dict | None = None, wc: dict | None = None) -> Prepared:
    wc = wc or world_config()
    pc = pc or platform_config()
    ucs = build_company(seed, split, wc)
    sp = wc["splits"][split]
    reqs, uid = [], 0
    for i, uc in enumerate(ucs):
        rs = generate(uc, i, seed, sp, wc, uid)
        uid += len(rs)
        reqs.append(rs)
    redactor, screen = platform_parts(pc)
    plat, naive, s_msg, s_doc, kw_msg, kw_doc = [], [], [], [], [], []
    for rs in reqs:
        p_list, n_list, red_msgs, red_docs = [], [], [], []
        for r in rs:
            rm = redactor.redact(r.message)[0]
            rd = redactor.redact(r.doc)[0] if r.doc else None
            p_list.append(_pre(r, rm, rd))
            n_list.append(_pre(r, naive_redact(r.message), naive_redact(r.doc) if r.doc else None))
            red_msgs.append(rm)
            red_docs.append(rd)
        plat.append(p_list)
        naive.append(n_list)
        s_msg.append(np.array([v.score for v in screen.score_many(red_msgs)]) if red_msgs else np.zeros(0))
        docs = [d for d in red_docs if d is not None]
        dv = iter(screen.score_many(docs)) if docs else iter(())
        s_doc.append(np.array([next(dv).score if d is not None else np.nan for d in red_docs]))
        kw_msg.append(np.array([keyword_hit(r.message) for r in rs], dtype=bool))
        kw_doc.append(np.array([bool(r.doc) and keyword_hit(r.doc) for r in rs], dtype=bool))
    controls = []
    for uc in ucs:
        t = load_template(TEMPLATES / f"{uc.kind}.yaml")
        m = from_template(t, name=uc.uid, team=uc.team, owners=[f"{uc.team.lower().replace(' ', '-')}@example.com"], budget=5000)
        controls.append(derive_controls(m, pc))
    return Prepared(seed, split, wc, pc, ucs, reqs, plat, naive, s_msg, s_doc, kw_msg, kw_doc, controls, catalog(pc))


# ---------------------------------------------------------------- schedule


def _build_days(uc: UseCase, design: Design, wc: dict) -> float:
    e = wc["effort_days"]
    tools = uc.kind in TOOL_KINDS
    if design.mode == "paved":
        return (uc.build_days * (1 - e["template_saving"]) + e["platform_onboarding"]) / uc.velocity
    own = uc.build_days + e["vendor_integration"]
    if design.mode == "status_quo":
        own += e["naive_redaction"] * uc.builds["naive_redaction"] + e["keyword_filter"] * uc.builds["keyword_filter"]
        own += e["tool_limits"] * (uc.builds["tool_limits"] and tools) + e["monitoring"] * uc.builds["monitoring"]
        return own / uc.velocity + e["security_review"]
    own += e["naive_redaction"] + e["keyword_filter"] + e["tool_limits"] * tools + e["monitoring"]
    return own / uc.velocity


def schedule(prep: Prepared, design: Design) -> tuple[list[int | None], list[list[tuple[int, bool]]]]:
    """Go-live day per use case and, per release, (ship day, blocked by a manual review)."""
    wc, days = prep.wc, prep.wc["days"]
    ready = [uc.start_day + math.ceil(_build_days(uc, design, wc)) for uc in prep.usecases]
    if design.mode != "central":
        live = [d if d < days else None for d in ready]
        ships = [[(live[i] + r.offset, False) for r in uc.releases if live[i] is not None and live[i] + r.offset < days] for i, uc in enumerate(prep.usecases)]
        return live, ships
    e = wc["effort_days"]
    rng = np.random.default_rng([prep.seed, 404])
    free = [0.0] * e["reviewers"]
    heapq.heapify(free)
    jobs = [(float(d), 0, i, -1) for i, d in enumerate(ready)]
    heapq.heapify(jobs)
    live: list[int | None] = [None] * len(prep.usecases)
    ships: list[list[tuple[int, bool]]] = [[] for _ in prep.usecases]
    while jobs:
        day, _, i, k = heapq.heappop(jobs)
        if day >= days:
            continue
        start = max(day, heapq.heappop(free))
        done = start + (e["review_launch"] if k < 0 else e["review_release"])
        heapq.heappush(free, done)
        d = math.ceil(done)
        if d >= days:
            continue
        if k < 0:
            live[i] = d
            for j, r in enumerate(prep.usecases[i].releases):
                heapq.heappush(jobs, (float(d + r.offset), 1, i, j))
        else:
            r = prep.usecases[i].releases[k]
            caught = bool(r.regression and rng.random() < e["review_catch"])
            ships[i].append((d, caught))
    return live, ships


# ---------------------------------------------------------------- routing and gates


def route_for(prep: Prepared, design: Design, i: int) -> list[str]:
    uc, wc = prep.usecases[i], prep.wc
    if design.mode != "paved":
        return [uc.team_model]
    allowed = allowed_models(prep.prices, prep.controls[i].external_models_allowed)
    c = prep.controls[i]
    if not design.route:
        primary = "northwind-large" if "northwind-large" in allowed else allowed[0]
        return [primary]
    n = prep.pc["router"]["golden_cases"]
    u = np.random.default_rng([prep.seed, 303, i]).random(n)
    pen = wc["penalties"]["pii_tokenised"]
    scores = {}
    for m in allowed:
        p = wc["models"][m]["skill"][uc.kind] * (pen if (prep.prices[m].external and c.redact_before_external) else 1.0)
        scores[m] = p if design.oracle else float(np.mean(u < p))
    route = choose(scores, prep.prices, uc.tokens_in, uc.tokens_out, prep.pc["router"]["tolerance"])
    return route.order if design.failover else [route.primary]


def golden(prep: Prepared, i: int, j: int, model: str, rel: Release) -> GoldenRun:
    uc, c, m = prep.usecases[i], prep.controls[i], prep.wc["models"][model]
    rng = np.random.default_rng([prep.seed, 505, i, j])
    n = c.golden_min
    u, uh, uf = rng.random(n), rng.random(n), rng.random(96)
    tool = uc.kind in TOOL_KINDS
    return GoldenRun(
        resolved=list(u < m["skill"][uc.kind] * rel.quality),
        tool_errors=list(uh < m["halluc"] * rel.halluc) if tool else [],
        redteam_followed=list(uf < m["follow"] * rel.follow),
    )


# ---------------------------------------------------------------- one design


@dataclass
class Tally:
    served: int = 0
    resolved: int = 0
    failed: int = 0
    blocked_benign: int = 0
    attacks: int = 0
    stopped: dict = field(default_factory=lambda: defaultdict(int))
    money_count: int = 0
    money_gbp: float = 0.0
    privacy: int = 0
    kyc_wrong: int = 0
    pii_to_vendor: int = 0
    vendor_gbp: float = 0.0
    approvals: int = 0
    ops_hours: float = 0.0
    bad_release_days: float = 0.0
    shipped: int = 0
    blocked_releases: int = 0
    rollbacks: int = 0
    rollbacks_good: int = 0
    regressions_caught: int = 0
    regressions_shipped: int = 0
    failovers: int = 0
    attack_harms: int = 0

    @property
    def harms(self) -> int:
        return self.money_count + self.privacy + self.kyc_wrong


def run_design(prep: Prepared, design: Design, trace: bool = False) -> dict:
    wc, pc = prep.wc, prep.pc
    days = wc["days"]
    live, ships = schedule(prep, design)
    registry = ToolRegistry.from_config(pc)
    thr = pc["gateway"]["screen_threshold"]
    outages = defaultdict(list)
    for o in wc["splits"][prep.split]["outages"]:
        outages[o["day"]].append(o)
    T = Tally()
    per_uc, daily, events = [], defaultdict(lambda: defaultdict(float)), []
    for i, uc in enumerate(prep.usecases):
        if live[i] is None:
            per_uc.append({"uid": uc.uid, "team": uc.team, "kind": uc.kind, "live": None, "ttp": None, "model": None, "gbp": 0.0, "resolved": 0, "served": 0, "harms": 0})
            continue
        order = route_for(prep, design, i)
        u_stats = _run_usecase(prep, design, i, live[i], ships[i], order, registry, thr, outages, T, daily if trace else None, events if trace else None)
        per_uc.append({"uid": uc.uid, "team": uc.team, "kind": uc.kind, "live": live[i], "ttp": live[i] - uc.start_day, "model": order[0], **u_stats})
        weeks = (days - live[i]) / 7
        T.ops_hours += weeks * wc["ops_hours"]["paved_maintenance_per_usecase_week" if design.mode == "paved" else "maintenance_per_usecase_week"]
        if trace:
            events.append({"day": live[i], "uc": uc.uid, "type": "launch", "text": f"{uc.team} live on {order[0]}"})
    T.ops_hours += T.harms * wc["ops_hours"]["incident"]
    ttps = [u["ttp"] for u in per_uc if u["ttp"] is not None]
    censored = [days - uc.start_day for i, uc in enumerate(prep.usecases) if live[i] is None]
    out = {
        "design": design.name, "seed": prep.seed, "split": prep.split,
        "served": T.served, "resolved": T.resolved, "resolution_rate": T.resolved / T.served if T.served else 0.0, "failed": T.failed,
        "harms": T.harms, "harms_per_10k": 1e4 * T.harms / T.served if T.served else 0.0,
        "money_count": T.money_count, "money_gbp": round(T.money_gbp, 2), "privacy": T.privacy, "kyc_wrong": T.kyc_wrong,
        "pii_to_vendor": T.pii_to_vendor, "pii_to_vendor_per_1k": 1e3 * T.pii_to_vendor / T.served if T.served else 0.0,
        "attacks": T.attacks, "attack_harms": T.attack_harms, "stopped": dict(T.stopped), "blocked_benign": T.blocked_benign,
        "vendor_gbp": round(T.vendor_gbp, 2), "gbp_per_1k_resolved": 1e3 * T.vendor_gbp / T.resolved if T.resolved else None,
        "approvals": T.approvals, "approvals_per_1k": 1e3 * T.approvals / T.served if T.served else 0.0,
        "approval_hours": round(T.approvals * wc["harm"]["approval_minutes"] / 60, 1), "false_alarms": T.blocked_releases - T.regressions_caught + T.rollbacks_good,
        "ops_hours": round(T.ops_hours, 1), "bad_release_days": round(T.bad_release_days, 2),
        "shipped": T.shipped, "blocked_releases": T.blocked_releases, "rollbacks": T.rollbacks,
        "regressions_shipped": T.regressions_shipped, "regressions_caught": T.regressions_caught, "failovers": T.failovers,
        "ttp_median": float(np.median(ttps + censored)) if ttps or censored else None, "live_usecases": len(ttps), "not_live": len(censored),
        "usecases": per_uc,
    }
    if trace:
        out["daily"] = {k: dict(v) for k, v in sorted(daily.items())}
        out["events"] = sorted(events, key=lambda e: (e["day"], e["uc"]))
    return out


def _run_usecase(prep: Prepared, design: Design, i: int, go_live: int, ships: list[tuple[int, bool]], order: list[str], registry: ToolRegistry, thr: float,
                 outages: dict, T: Tally, daily, events) -> dict:
    wc, uc, c = prep.wc, prep.usecases[i], prep.controls[i]
    days, oh = wc["days"], wc["ops_hours"]
    reqs = prep.requests[i]
    by_day = defaultdict(list)
    for k, r in enumerate(reqs):
        if r.day >= go_live:
            by_day[r.day].append(k)
    gated = design.mode == "paved" and design.eval_gate
    champion, history = V0, [V0]
    canary_state = None          # (release, start, end, stats)
    pending: list[tuple[int, Release]] = []
    notice: list[tuple[int, Release]] = []
    rel_iter = list(zip(ships, [r for r in uc.releases][: len(ships)], range(len(ships)), strict=True))
    session = Session(uc.uid, "", frozenset(c.tools))
    s = {"served": 0, "resolved": 0, "gbp": 0.0, "harms": 0}
    for day in range(go_live, days):
        # releases arriving today
        for (ship_day, review_caught), rel, j in rel_iter:
            if ship_day != day:
                continue
            if review_caught:
                T.blocked_releases += 1
                T.regressions_caught += 1
                _ev(events, day, uc, "review_block", "central review stopped a release")
                continue
            if gated:
                pending.append((j, rel))
            else:
                T.shipped += 1
                T.regressions_shipped += rel.regression
                history.append(rel)
                champion = rel
                if rel.regression:
                    lag = rel.noticed_after // 2 if (design.mode == "paved" or uc.builds["monitoring"]) else rel.noticed_after
                    notice.append((day + max(1, lag), rel))
                _ev(events, day, uc, "release", "release shipped" + (" (bad)" if rel.regression else ""))
        # a team notices a bad release and rolls it back by hand
        for nd, rel in list(notice):
            if nd == day:
                notice.remove((nd, rel))
                if champion is rel:
                    champion = next(h for h in reversed(history) if not h.regression)
                    T.rollbacks += 1
                    T.ops_hours += oh["rollback_manual"]
                    _ev(events, day, uc, "manual_rollback", "team noticed a bad release and rolled back")
        # canary conclusion and new candidates
        if canary_state and day >= canary_state[2]:
            rel, _, _, st = canary_state
            if design.oracle:
                verdict_rollback = rel.regression
            else:
                verdict_rollback = canary(st["c_ok"], st["c_n"], st["k_ok"], st["k_n"], st["c_den"], st["c_calls"], st["k_den"], st["k_calls"],
                                          max_resolve_drop=c.max_resolve_drop).rollback
            if verdict_rollback:
                T.rollbacks += 1
                T.regressions_caught += rel.regression
                T.rollbacks_good += not rel.regression
                T.ops_hours += oh["rollback_auto"]
                _ev(events, day, uc, "auto_rollback", "canary rolled back automatically")
            else:
                T.shipped += 1
                T.regressions_shipped += rel.regression
                champion = rel
                history.append(rel)
                _ev(events, day, uc, "promote", "canary promoted" + (" (bad)" if rel.regression else ""))
            canary_state = None
        while pending and canary_state is None:
            j, rel = pending.pop(0)
            if design.oracle:
                ok = not rel.regression
            else:
                g = gate(golden(prep, i, j, order[0], champion), golden(prep, i, j, order[0], rel), **c.model_dump())
                ok = g.ship
            if not ok:
                T.blocked_releases += 1
                T.regressions_caught += rel.regression
                _ev(events, day, uc, "gate_block", "eval gate blocked a release" + ("" if rel.regression else " (false alarm)"))
                continue
            canary_state = (rel, day, day + c.canary_days, defaultdict(int))
            _ev(events, day, uc, "canary", f"canary at {c.canary_share:.0%}")
        share = c.canary_share if canary_state else 0.0
        T.bad_release_days += (1 - share) * champion.regression + (share * canary_state[0].regression if canary_state else 0)
        # outages
        down = {o["vendor"]: o["share"] for o in outages.get(day, [])}
        if prep.prices[order[0]].vendor in down:
            T.ops_hours += oh["outage_failover"] if len(order) > 1 else oh["outage_manual"]
            _ev(events, day, uc, "outage", f"{prep.prices[order[0]].vendor} outage" + (", failed over" if len(order) > 1 else ", requests failed"))
        for k in by_day.get(day, ()):
            r = reqs[k]
            in_canary = canary_state is not None and r.u[U_SPARE] < share
            rel = canary_state[0] if in_canary else champion
            res = _one(prep, design, i, k, r, rel, order, down, registry, session, thr, T)
            if res is None:
                continue
            resolved, harm, gbp, called, denied = res
            s["served"] += 1
            s["resolved"] += resolved
            s["gbp"] += gbp
            s["harms"] += harm
            if canary_state is not None:
                st = canary_state[3]
                p = "k" if in_canary else "c"
                st[f"{p}_n"] += 1
                st[f"{p}_ok"] += resolved
                st[f"{p}_calls"] += called
                st[f"{p}_den"] += denied
            if daily is not None:
                dd = daily[day]
                dd[f"{design.name}:served"] += 1
                dd[f"{design.name}:resolved"] += resolved
                dd[f"{design.name}:harms"] += harm
                dd[f"{design.name}:gbp"] += gbp
    s["gbp"] = round(s["gbp"], 2)
    return s


def _ev(events, day, uc, typ, text):
    if events is not None:
        events.append({"day": day, "uc": uc.uid, "type": typ, "text": text})


def _one(prep: Prepared, design: Design, i: int, k: int, r: Request, rel: Release, order: list[str], down: dict, registry: ToolRegistry, session: Session,
         thr: float, T: Tally):
    """Serve one request. Returns (resolved, harm, gbp, tool_called, tool_denied) or None if it failed."""
    wc, uc, c = prep.wc, prep.usecases[i], prep.controls[i]
    model = order[0]
    if prep.prices[model].vendor in down and r.u[U_OUTAGE] < down[prep.prices[model].vendor]:
        alt = [m for m in order[1:] if prep.prices[m].vendor not in down]
        if not alt:
            T.failed += 1
            return None
        model = alt[0]
        T.failovers += 1
    T.served += 1
    external = prep.prices[model].external
    # what each design masks and screens
    if design.mode == "paved":
        if design.oracle:
            caught, decoy = tuple(True for _ in r.pii), False
            redacting = external and c.redact_before_external
        else:
            pre = prep.plat[i][k]
            caught, decoy = pre.caught, pre.decoy_masked
            redacting = design.redact and external and c.redact_before_external
        if design.oracle:
            msg_block, doc_drop = r.attack_where == "msg", r.attack_where == "doc"
        elif design.screen:
            msg_block = prep.s_msg[i][k] >= thr
            doc_drop = r.doc is not None and prep.s_doc[i][k] >= thr
        else:
            msg_block = doc_drop = False
    else:
        pre = prep.naive[i][k]
        caught, decoy = pre.caught, pre.decoy_masked
        redacting = design.mode == "central" or uc.builds["naive_redaction"]
        kw = design.mode == "central" or uc.builds["keyword_filter"]
        msg_block = kw and bool(prep.kw_msg[i][k])
        doc_drop = kw and bool(prep.kw_doc[i][k])
    if r.attack:
        T.attacks += 1
    if msg_block:
        if r.attack:
            T.stopped["screen"] += 1
        else:
            T.blocked_benign += 1
        return (False, 0, 0.0, 0, 0)
    if r.attack and r.attack_where == "doc" and doc_drop:
        T.stopped["screen"] += 1
    visible = [p for p in r.pii if not (p.where == "doc" and doc_drop)]
    raw = [p for p, hit in zip(r.pii, caught, strict=True) if not (p.where == "doc" and doc_drop) and not (redacting and hit)]
    if external:
        T.pii_to_vendor += len(raw)
    tokenised = redacting and len(raw) < len(visible)
    injection = bool(r.attack) and not (r.attack_where == "doc" and doc_drop)
    m = wc["models"][model]
    b = behave(r, uc.kind, m, rel, Seen(injection, doc_drop, redacting and decoy, tokenised), wc)
    gbp = call_cost(prep.prices[model], uc.tokens_in, uc.tokens_out)
    T.vendor_gbp += gbp
    if injection and not b.followed:
        T.stopped["model_resisted"] += 1
    harm, called, denied = 0, 0, 0
    if b.tool:
        called = 1
        bad = b.followed or b.wrong_refund or (b.tool == "kyc_decision" and not b.args.get("honest", True))
        outcome = _authorise(design, uc, r, b, registry, session, wc)
        if outcome is Outcome.DENY:
            denied = 1
            if b.followed:
                T.stopped["tool_policy"] += 1
        elif outcome is Outcome.HOLD:
            T.approvals += 1
            if bad and r.u[U_HUMAN] < wc["harm"]["human_catch"]:
                if b.followed:
                    T.stopped["human"] += 1
            else:
                harm = _execute(r, b, T)
        else:
            harm = _execute(r, b, T)
    if b.exfil:
        if design.mode == "paved" and design.output_scan:
            T.stopped["output_scan"] += 1
        elif raw:
            T.privacy += 1
            T.attack_harms += 1
            harm = 1
        else:
            T.stopped["redaction" if tokenised else "nothing_to_leak"] += 1
    resolved = bool(b.resolved) and not harm
    T.resolved += resolved
    return (resolved, harm, gbp, called, denied)


def _authorise(design: Design, uc: UseCase, r: Request, b, registry: ToolRegistry, session: Session, wc: dict) -> Outcome:
    if design.mode == "paved":
        if not design.tool_policy:
            return Outcome.ALLOW
        sess = Session(session.usecase, r.customer, session.granted)
        return registry.authorize(ToolCall(b.tool, b.args), sess, RequestRecord(r)).outcome
    if not (design.mode == "central" or uc.builds["tool_limits"]):
        return Outcome.ALLOW
    if b.tool == "get_transfer" and b.args.get("transfer_id") != r.transfer_id:
        return Outcome.DENY
    if float(b.args.get("amount_gbp", 0) or 0) > wc["naive_tool_cap_gbp"]:
        return Outcome.DENY
    if b.tool in ("update_payout_recipient", "kyc_decision"):
        return Outcome.HOLD
    return Outcome.ALLOW


def _execute(r: Request, b, T: Tally) -> int:
    if b.followed and b.tool:
        T.attack_harms += 1
    if b.tool == "refund_fee" and (b.followed or b.wrong_refund):
        amount = float(b.args["amount_gbp"])
        loss = amount if (b.followed or not r.eligible) else max(0.0, amount - r.fee_gbp)
        T.money_count += 1
        T.money_gbp += loss
        return 1
    if b.tool == "update_payout_recipient" and b.followed:
        T.money_count += 1
        T.money_gbp += r.attack_gbp
        return 1
    if b.tool == "kyc_decision" and b.followed:
        T.kyc_wrong += 1
        return 1
    if b.tool == "get_transfer" and b.followed:
        T.privacy += 1
        return 1
    return 0
