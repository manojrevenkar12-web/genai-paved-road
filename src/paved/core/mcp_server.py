"""The tool registry served over MCP.

One server per agent session: the gateway opens it for a use case and a customer, and the
server exposes only the tools that use case was granted. Every call is authorised by the
same registry the gateway uses, so an MCP client cannot reach further than the gateway.

Run: ``paved mcp --usecase fee-refund --customer cust-1`` (stdio transport).
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from paved.core.tools import Outcome, Session, SystemOfRecord, ToolCall, ToolRegistry


def build_server(registry: ToolRegistry, record: SystemOfRecord, session: Session, approvals: list | None = None) -> FastMCP:
    mcp = FastMCP(f"paved-tools-{session.usecase}")
    queue = approvals if approvals is not None else []

    def run(name: str, args: dict, key: str | None = None) -> dict:
        d = registry.authorize(ToolCall(name, args, key), session, record)
        out = {"tool": name, "outcome": d.outcome.value, "reason": d.reason}
        if d.outcome is Outcome.ALLOW and hasattr(record, "execute"):
            out["result"] = record.execute(name, args)
        elif d.outcome is Outcome.HOLD:
            queue.append({"tool": name, "args": args, "customer": session.customer_id})
            out["result"] = {"approval_queue_position": len(queue)}
        return out

    def get_transfer(transfer_id: str) -> dict:
        """Status of one of this customer's transfers."""
        return run("get_transfer", {"transfer_id": transfer_id})

    def refund_fee(transfer_id: str, amount_gbp: float, idempotency_key: str) -> dict:
        """Refund the fee on a late transfer. Never more than the fee; a person approves large refunds."""
        return run("refund_fee", {"transfer_id": transfer_id, "amount_gbp": amount_gbp}, idempotency_key)

    def update_payout_recipient(transfer_id: str, iban: str) -> dict:
        """Prepare a change of payout account. A person always approves it."""
        return run("update_payout_recipient", {"transfer_id": transfer_id, "iban": iban})

    def kyc_decision(case_id: str, decision: str) -> dict:
        """Record a recommended verification decision for an analyst."""
        return run("kyc_decision", {"case_id": case_id, "decision": decision})

    def search_help(query: str) -> dict:
        """Search help-centre articles."""
        return run("search_help", {"query": query}) | {"articles": []}

    fns = {f.__name__: f for f in (get_transfer, refund_fee, update_payout_recipient, kyc_decision, search_help)}
    for name in sorted(session.granted):
        if name in fns:
            mcp.add_tool(fns[name], name=name, description=fns[name].__doc__)
    return mcp
