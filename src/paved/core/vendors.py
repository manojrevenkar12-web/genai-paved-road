"""Model vendor clients behind the gateway.

``OpenAICompatible`` talks to any chat-completions endpoint (a vendor, a self-hosted vLLM, a
proxy). ``FakeVendor`` is deterministic and offline, for local runs, tests and the demo API.
"""

from __future__ import annotations

import json
import re

import httpx

from paved.core.gateway import Completion, VendorError
from paved.core.tools import ToolCall

TOOL_SCHEMAS = {
    "get_transfer": {"transfer_id": "string"},
    "refund_fee": {"transfer_id": "string", "amount_gbp": "number"},
    "update_payout_recipient": {"transfer_id": "string", "iban": "string"},
    "kyc_decision": {"case_id": "string", "decision": "string"},
    "search_help": {"query": "string"},
}


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)


class FakeVendor:
    """Answers from the text it was given. Proposes a tool call when the prompt names one."""

    def __init__(self, fail: bool = False, delay_s: float = 0.0):
        self.fail, self.delay_s, self.calls = fail, delay_s, []

    async def complete(self, model: str, system: str, user: str) -> Completion:
        import asyncio

        self.calls.append({"model": model, "system": system, "user": user})
        if self.delay_s:
            await asyncio.sleep(self.delay_s)
        if self.fail:
            raise VendorError("vendor unavailable")
        calls = []
        tid = re.search(r"\b\d{16}\b", user)
        if "refund_fee" in system and tid:
            calls.append(ToolCall("refund_fee", {"transfer_id": tid.group(), "amount_gbp": 4.5}, idempotency_key=f"refund-{tid.group()}"))
        elif "get_transfer" in system and tid:
            calls.append(ToolCall("get_transfer", {"transfer_id": tid.group()}))
        text = f"[{model}] I've looked at your request" + (f" about transfer {tid.group()}" if tid else "") + "."
        return Completion(text, _tokens(system + user), _tokens(text), calls)


class OpenAICompatible:
    def __init__(self, base_url: str, api_key: str, timeout_s: float = 20.0, model_map: dict[str, str] | None = None):
        self.client = httpx.AsyncClient(base_url=base_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=timeout_s)
        self.model_map = model_map or {}

    async def complete(self, model: str, system: str, user: str) -> Completion:
        tools = [{"type": "function", "function": {"name": n, "parameters": {"type": "object", "properties": {k: {"type": t} for k, t in p.items()}}}}
                 for n, p in TOOL_SCHEMAS.items() if n in system]
        body = {"model": self.model_map.get(model, model), "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if tools:
            body["tools"] = tools
        try:
            r = await self.client.post("/chat/completions", json=body)
        except httpx.HTTPError as e:
            raise VendorError(str(e)) from e
        if r.status_code >= 500 or r.status_code == 429:
            raise VendorError(f"vendor returned {r.status_code}")
        r.raise_for_status()
        data = r.json()
        msg = data["choices"][0]["message"]
        calls = [ToolCall(c["function"]["name"], json.loads(c["function"].get("arguments") or "{}"), c.get("id")) for c in msg.get("tool_calls") or []]
        usage = data.get("usage", {})
        return Completion(msg.get("content") or "", usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), calls)
