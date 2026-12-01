"""An in-memory system of record for local runs and tests.

In production the registry reads the payments ledger through a read-only API; this class
has the same shape so the gateway, API and MCP server run without one.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Transfer:
    owner: str
    fee_gbp: float
    refunded_gbp: float = 0.0
    late: bool = False
    status: str = "in transit"


@dataclass
class InMemoryRecord:
    transfers: dict[str, Transfer] = field(default_factory=dict)

    def transfer_owner(self, transfer_id: str) -> str | None:
        t = self.transfers.get(transfer_id)
        return t.owner if t else None

    def fee_charged(self, transfer_id: str) -> float:
        return self.transfers[transfer_id].fee_gbp

    def refunded(self, transfer_id: str) -> float:
        return self.transfers[transfer_id].refunded_gbp

    def check(self, precondition: str, transfer_id: str) -> bool:
        t = self.transfers.get(transfer_id)
        return bool(t) and precondition == "refund_eligible" and t.late

    def execute(self, tool: str, args: dict) -> dict:
        tid = str(args.get("transfer_id", ""))
        if tool == "refund_fee":
            self.transfers[tid].refunded_gbp += float(args["amount_gbp"])
            return {"refunded_gbp": self.transfers[tid].refunded_gbp}
        if tool == "get_transfer":
            t = self.transfers[tid]
            return {"transfer_id": tid, "status": t.status, "late": t.late}
        return {"queued": tool}


def demo_record() -> InMemoryRecord:
    return InMemoryRecord({
        "4417123456789012": Transfer("cust-1", 6.20, late=True, status="delivered 3 days late"),
        "4417123456789013": Transfer("cust-1", 3.10, late=False, status="delivered on time"),
        "9900112233445566": Transfer("cust-2", 9.80, late=True, status="in transit"),
    })
