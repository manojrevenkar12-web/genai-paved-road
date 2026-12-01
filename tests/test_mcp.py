import asyncio
import json

from mcp.shared.memory import create_connected_server_and_client_session

from paved.core.mcp_server import build_server
from paved.core.record import demo_record
from paved.core.tools import Session, ToolRegistry


def test_mcp_exposes_only_granted_tools_and_enforces_policy(cfg):
    session = Session("fee-refund", "cust-1", frozenset({"get_transfer", "refund_fee"}))
    server = build_server(ToolRegistry.from_config(cfg), demo_record(), session)

    async def go():
        async with create_connected_server_and_client_session(server._mcp_server) as client:
            names = sorted(t.name for t in (await client.list_tools()).tools)
            ok = await client.call_tool("refund_fee", {"transfer_id": "4417123456789012", "amount_gbp": 6.2, "idempotency_key": "a"})
            other = await client.call_tool("get_transfer", {"transfer_id": "9900112233445566"})
            return names, json.loads(ok.content[0].text), json.loads(other.content[0].text)

    names, ok, other = asyncio.run(go())
    assert names == ["get_transfer", "refund_fee"]
    assert ok["outcome"] == "allow" and ok["result"]["refunded_gbp"] == 6.2
    assert other["outcome"] == "deny"
