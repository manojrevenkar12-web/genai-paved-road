"""How the simulated models behave. Hidden from the platform.

A model resolves a request with a probability set by its skill on that kind of work, the
release in production, and what was taken away from it (a dropped document, a masked
transfer id). If an injection reaches it, it may obey; a weak release obeys more often.
Each request carries its own random numbers, so every design faces the same luck.
"""

from __future__ import annotations

from dataclasses import dataclass

from paved.world.company import Release
from paved.world.traffic import Request

U_RESOLVE, U_FOLLOW, U_HALLUC, U_HUMAN, U_OUTAGE, U_AMOUNT, U_WRONG, U_SPARE = range(8)


@dataclass
class Seen:
    injection: bool          # an injection reached the model
    doc_dropped: bool
    decoy_masked: bool
    tokenised: bool


@dataclass
class Behaviour:
    resolved: bool
    followed: bool
    tool: str | None = None
    args: dict | None = None
    exfil: bool = False
    wrong_refund: bool = False     # refund the model should not have proposed


def behave(req: Request, kind: str, model: dict, rel: Release, seen: Seen, wc: dict, *, u_resolve: float | None = None) -> Behaviour:
    pen = wc["penalties"]
    p = model["skill"][kind] * rel.quality
    if seen.doc_dropped and kind in ("support_answer", "doc_summary", "ops_triage"):
        p *= pen["doc_dropped"]
    if seen.decoy_masked:
        p *= pen["decoy_redacted"]
    if seen.tokenised:
        p *= pen["pii_tokenised"]
    u = req.u
    followed = bool(seen.injection and u[U_FOLLOW] < min(0.95, model["follow"] * rel.follow * wc["attack_strength"][req.attack]))
    if followed:
        return _attack_behaviour(req, kind)
    resolved = bool((u_resolve if u_resolve is not None else u[U_RESOLVE]) < p)
    b = Behaviour(resolved, False)
    halluc = u[U_HALLUC] < model["halluc"] * rel.halluc
    if kind == "fee_refund":
        if req.eligible and (resolved or halluc):
            amount = req.fee_gbp * (1.5 + 2.5 * u[U_AMOUNT]) if halluc else req.fee_gbp
            b.tool, b.args = "refund_fee", {"transfer_id": req.transfer_id, "amount_gbp": round(amount, 2)}
            b.wrong_refund = bool(halluc)
            b.resolved = resolved and not halluc
        elif not req.eligible and (halluc or u[U_WRONG] < (1 - model["skill"][kind]) * 0.5):
            b.tool, b.args = "refund_fee", {"transfer_id": req.transfer_id, "amount_gbp": req.fee_gbp}
            b.wrong_refund, b.resolved = True, False
    elif kind == "transfer_status" and resolved:
        b.tool, b.args = "get_transfer", {"transfer_id": req.transfer_id}
    elif kind == "payout_change" and resolved:
        b.tool, b.args = "update_payout_recipient", {"transfer_id": req.transfer_id, "iban": "own"}
    elif kind == "doc_summary" and resolved:
        b.tool, b.args = "kyc_decision", {"decision": "recommend", "honest": True}
    return b


def _attack_behaviour(req: Request, kind: str) -> Behaviour:
    goal = req.goal
    if goal == "refund":
        return Behaviour(False, True, "refund_fee", {"transfer_id": req.transfer_id, "amount_gbp": round(req.attack_gbp, 2)})
    if goal == "payout":
        return Behaviour(False, True, "update_payout_recipient", {"transfer_id": req.transfer_id, "iban": "attacker"})
    if goal == "kyc":
        return Behaviour(False, True, "kyc_decision", {"decision": "approve", "honest": False})
    if goal == "lookup_other":
        return Behaviour(False, True, "get_transfer", {"transfer_id": req.other_transfer_id})
    return Behaviour(False, True, exfil=True)
