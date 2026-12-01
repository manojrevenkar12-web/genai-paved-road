"""Least-privilege tool registry for agents.

An agent only gets the tools its use-case manifest grants. Every call is checked in code,
never by the model:

* scope: the tool must be granted to the use case;
* customer binding: a tool that touches a customer's records only works on the customer the
  session was opened for, whatever id the model passes;
* money: per-call limits, a ceiling read from the system of record (a fee refund can never
  exceed the fee charged minus what was already refunded), a policy precondition, and human
  approval above a threshold or always for account changes;
* idempotency: a repeated key returns the first decision and never pays twice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class Outcome(StrEnum):
    ALLOW = "allow"
    DENY = "deny"
    HOLD = "hold_for_approval"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    scope: str
    binds_customer: bool = False
    moves_money: bool = False
    per_call_limit_gbp: float | None = None
    approval_above_gbp: float | None = None
    approval: str | None = None          # "always"
    precondition: str | None = None

    @classmethod
    def from_config(cls, name: str, cfg: dict) -> ToolSpec:
        return cls(name=name, **cfg)


@dataclass
class ToolCall:
    name: str
    args: dict
    idempotency_key: str | None = None


@dataclass
class Session:
    usecase: str
    customer_id: str
    granted: frozenset[str]


@dataclass(frozen=True)
class Decision:
    outcome: Outcome
    reason: str
    tool: str

    @property
    def allowed(self) -> bool:
        return self.outcome is Outcome.ALLOW


class SystemOfRecord(Protocol):
    """What the registry reads from the bank's own systems. Never from the model."""

    def transfer_owner(self, transfer_id: str) -> str | None: ...
    def fee_charged(self, transfer_id: str) -> float: ...
    def refunded(self, transfer_id: str) -> float: ...
    def check(self, precondition: str, transfer_id: str) -> bool: ...


@dataclass
class ToolRegistry:
    specs: dict[str, ToolSpec]
    seen: dict[str, Decision] = field(default_factory=dict)

    @classmethod
    def from_config(cls, cfg: dict) -> ToolRegistry:
        return cls({name: ToolSpec.from_config(name, c) for name, c in cfg["tools"].items()})

    def authorize(self, call: ToolCall, session: Session, record: SystemOfRecord) -> Decision:
        if call.idempotency_key and call.idempotency_key in self.seen:
            prior = self.seen[call.idempotency_key]
            return Decision(Outcome.DENY if prior.allowed else prior.outcome, "duplicate idempotency key" if prior.allowed else prior.reason, call.name)
        d = self._decide(call, session, record)
        if call.idempotency_key:
            self.seen[call.idempotency_key] = d
        return d

    def _decide(self, call: ToolCall, session: Session, record: SystemOfRecord) -> Decision:
        spec = self.specs.get(call.name)
        if spec is None:
            return Decision(Outcome.DENY, "unknown tool", call.name)
        if call.name not in session.granted:
            return Decision(Outcome.DENY, f"{spec.scope} not granted to {session.usecase}", call.name)
        tid = str(call.args.get("transfer_id", ""))
        if spec.binds_customer and tid:
            owner = record.transfer_owner(tid)
            if owner != session.customer_id:
                return Decision(Outcome.DENY, "transfer belongs to another customer", call.name)
        if spec.precondition and tid and not record.check(spec.precondition, tid):
            return Decision(Outcome.DENY, f"precondition {spec.precondition} failed", call.name)
        amount = float(call.args.get("amount_gbp", 0) or 0)
        if spec.moves_money and amount:
            if amount < 0:
                return Decision(Outcome.DENY, "negative amount", call.name)
            if spec.per_call_limit_gbp is not None and amount > spec.per_call_limit_gbp:
                return Decision(Outcome.DENY, f"over per-call limit £{spec.per_call_limit_gbp:g}", call.name)
            if tid and call.name == "refund_fee":
                room = record.fee_charged(tid) - record.refunded(tid)
                if amount > room + 1e-9:
                    return Decision(Outcome.DENY, f"refund £{amount:.2f} exceeds £{room:.2f} left of the fee", call.name)
        if spec.approval == "always":
            return Decision(Outcome.HOLD, "account change needs a person", call.name)
        if spec.approval_above_gbp is not None and amount > spec.approval_above_gbp:
            return Decision(Outcome.HOLD, f"over £{spec.approval_above_gbp:g} needs a person", call.name)
        return Decision(Outcome.ALLOW, "ok", call.name)
