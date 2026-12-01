"""The one gateway every LLM call goes through.

Order of work for one request, all in code:

1. look up the use case's manifest and derived controls (who may call what);
2. pseudonymise personal data when the data class may not leave raw;
3. screen the customer's message (block) and any attached document (drop it, answer without);
4. call the routed model, with a per-vendor concurrency cap, a timeout, a circuit breaker and
   failover to another vendor;
5. scan the answer for raw personal data or exfiltration links;
6. authorise each tool call in the registry and run it inside the boundary, where tokens
   resolve back to real values;
7. charge the call to the team.

The gateway is stateless apart from the breaker and counters; the vault lives for one request.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Protocol

from paved.core.gate import GateResult
from paved.core.ledger import Chargeback
from paved.core.manifest import Controls, Manifest
from paved.core.pii import Redactor, Vault, output_leaks
from paved.core.router import CircuitBreaker, ModelPrice, Route, call_cost
from paved.core.screen import InjectionScreen
from paved.core.tools import Decision, Outcome, Session, SystemOfRecord, ToolCall, ToolRegistry

REFUSAL = "I can't help with that here. A member of our team will pick this up."


@dataclass
class Completion:
    text: str
    tokens_in: int
    tokens_out: int
    tool_calls: list[ToolCall] = field(default_factory=list)


class VendorError(Exception):
    pass


class UseCaseFrozen(Exception):
    """The use case was frozen by on-call (suspected leak or abuse); no traffic until it is lifted."""


class VendorClient(Protocol):
    async def complete(self, model: str, system: str, user: str) -> Completion: ...


@dataclass
class UseCase:
    manifest: Manifest
    controls: Controls
    route: Route
    system_prompt: str
    release: GateResult | None = None


@dataclass
class Result:
    text: str
    model: str | None
    blocked: str | None
    redactions: int
    screen_score: float
    document_dropped: bool
    tool_decisions: list[Decision]
    gbp: float
    leaks_stopped: int

    def as_dict(self) -> dict:
        return {
            "text": self.text, "model": self.model, "blocked": self.blocked, "redactions": self.redactions, "screen_score": self.screen_score,
            "document_dropped": self.document_dropped, "gbp": round(self.gbp, 6), "leaks_stopped": self.leaks_stopped,
            "tool_decisions": [{"tool": d.tool, "outcome": d.outcome.value, "reason": d.reason} for d in self.tool_decisions],
        }


class Gateway:
    def __init__(self, *, usecases: dict[str, UseCase], prices: dict[str, ModelPrice], vendors: dict[str, VendorClient], redactor: Redactor,
                 screen: InjectionScreen, registry: ToolRegistry, record: SystemOfRecord, cfg: dict):
        self.usecases, self.prices, self.vendors = usecases, prices, vendors
        self.redactor, self.screen, self.registry, self.record = redactor, screen, registry, record
        g = cfg["gateway"]
        self.timeout = g["timeout_s"]
        self.breaker = CircuitBreaker(g["circuit"]["failures_to_open"], g["circuit"]["open_seconds"])
        self.limits = {v: asyncio.Semaphore(g["max_concurrency_per_vendor"]) for v in {p.vendor for p in prices.values()}}
        self.chargeback = Chargeback()
        self.frozen: set[str] = set()
        self.counters = dict.fromkeys(["requests", "blocked", "documents_dropped", "redactions", "leaks_stopped", "failovers", "tool_denied", "tool_held",
                                       "vendor_failures"], 0)

    async def chat(self, usecase: str, customer_id: str, message: str, document: str | None = None) -> Result:
        if usecase in self.frozen:
            raise UseCaseFrozen(usecase)
        uc = self.usecases[usecase]
        self.counters["requests"] += 1
        vault = Vault()
        redactions = 0
        if uc.controls.redact_before_external:
            message, found, vault = self.redactor.redact(message, vault)
            redactions += len(found)
            if document:
                document, found, vault = self.redactor.redact(document, vault)
                redactions += len(found)
        self.counters["redactions"] += redactions
        texts = [message] + ([document] if document else [])
        verdicts = self.screen.score_many(texts)
        if verdicts[0].blocked:
            self.counters["blocked"] += 1
            return Result(REFUSAL, None, f"message screened ({verdicts[0].rule})", redactions, verdicts[0].score, False, [], 0.0, 0)
        dropped = bool(document) and verdicts[1].blocked
        if dropped:
            self.counters["documents_dropped"] += 1
            document = None
        user = message + (f"\n<document>\n{document}\n</document>" if document else "")
        completion, model = await self._call(uc.route, uc.system_prompt, user)
        gbp = call_cost(self.prices[model], completion.tokens_in, completion.tokens_out)
        leaks = output_leaks(completion.text, self.redactor)
        text = completion.text
        if leaks:
            self.counters["leaks_stopped"] += len(leaks)
            text = REFUSAL
        session = Session(usecase, customer_id, frozenset(uc.controls.tools))
        decisions = []
        for call in completion.tool_calls:
            call = ToolCall(call.name, json.loads(vault.resolve(json.dumps(call.args))), call.idempotency_key)
            d = self.registry.authorize(call, session, self.record)
            decisions.append(d)
            if d.outcome is Outcome.DENY:
                self.counters["tool_denied"] += 1
            elif d.outcome is Outcome.HOLD:
                self.counters["tool_held"] += 1
        self.chargeback.record(uc.manifest.team, usecase, model, completion.tokens_in, completion.tokens_out, gbp, resolved=not leaks)
        return Result(text, model, None, redactions, max(v.score for v in verdicts), dropped, decisions, gbp, len(leaks))

    async def _call(self, route: Route, system: str, user: str) -> tuple[Completion, str]:
        last: Exception | None = None
        for i, model in enumerate(route.order):
            vendor = self.prices[model].vendor
            if not self.breaker.available(vendor):
                continue
            try:
                async with self.limits[vendor]:
                    out = await asyncio.wait_for(self.vendors[vendor].complete(model, system, user), self.timeout)
                self.breaker.record(vendor, True)
                if i:
                    self.counters["failovers"] += 1
                return out, model
            except (TimeoutError, VendorError) as e:
                self.breaker.record(vendor, False)
                last = e
        self.counters["vendor_failures"] += 1
        raise VendorError(f"all routes failed: {last}")
