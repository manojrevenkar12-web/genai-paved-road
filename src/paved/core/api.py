"""HTTP front door: the gateway, the tool registry and chargeback as one stateless service.

Endpoints
  GET  /health
  GET  /v1/usecases                 manifests, derived controls and routes
  POST /v1/chat                     one request through the gateway
  POST /v1/tools/{name}             authorise (and in the demo record, run) a tool call
  GET  /v1/chargeback?by=team       spend by team, use case or model
  GET  /metrics                     Prometheus text format
"""

from __future__ import annotations

import json
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from paved.core.gateway import Gateway, UseCase, UseCaseFrozen, VendorError
from paved.core.manifest import derive_controls, from_template, load_template
from paved.core.pii import Redactor
from paved.core.record import InMemoryRecord, demo_record
from paved.core.router import allowed_models, catalog, choose
from paved.core.screen import InjectionScreen
from paved.core.tools import Outcome, Session, ToolCall, ToolRegistry
from paved.core.vendors import FakeVendor, OpenAICompatible
from paved.paths import REPORTS, TEMPLATES, platform_config, redteam_library


def build_gateway(cfg: dict | None = None, record: InMemoryRecord | None = None, vendors: dict | None = None) -> Gateway:
    cfg = cfg or platform_config()
    prices = catalog(cfg)
    routes = json.loads((REPORTS / "routes.json").read_text()) if (REPORTS / "routes.json").exists() else {}
    usecases = {}
    for path in sorted(TEMPLATES.glob("*.yaml")):
        t = load_template(path)
        name = path.stem.replace("_", "-")
        m = from_template(t, name=name, team="demo", owners=["platform-oncall@example.com"], budget=1000)
        c = derive_controls(m, cfg)
        allowed = allowed_models(prices, c.external_models_allowed)
        scores = routes.get(t["kind"], {n: 1.0 for n in allowed})
        route = choose({k: v for k, v in scores.items() if k in allowed} or {n: 1.0 for n in allowed}, prices, 800, 200, cfg["router"]["tolerance"])
        tools = ", ".join(c.tools) if c.tools else "none"
        usecases[name] = UseCase(m, c, route, t["system_prompt"] + f"\nTools you may call: {tools}.")
    if vendors is None:
        if os.environ.get("PAVED_VENDOR_URL"):
            client = OpenAICompatible(os.environ["PAVED_VENDOR_URL"], os.environ.get("PAVED_VENDOR_KEY", ""))
            vendors = {v: client for v in {p.vendor for p in prices.values()}}
        else:
            vendors = {v: FakeVendor() for v in {p.vendor for p in prices.values()}}
    gw = Gateway(usecases=usecases, prices=prices, vendors=vendors, redactor=Redactor(cfg["names"]),
                 screen=InjectionScreen(redteam_library(), cfg["gateway"]["screen_threshold"]), registry=ToolRegistry.from_config(cfg),
                 record=record or demo_record(), cfg=cfg)
    gw.frozen = {u.strip() for u in os.environ.get("PAVED_FROZEN", "").split(",") if u.strip()}
    return gw


class ChatIn(BaseModel):
    usecase: str
    customer_id: str
    message: str
    document: str | None = None


class ToolIn(BaseModel):
    usecase: str
    customer_id: str
    args: dict
    idempotency_key: str | None = None


def create_app(gateway: Gateway | None = None) -> FastAPI:
    gw = gateway or build_gateway()
    app = FastAPI(title="genai-paved-road gateway", version="0.1.0")

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "usecases": len(gw.usecases), "frozen": sorted(gw.frozen)}

    @app.get("/v1/usecases")
    def usecases() -> list[dict]:
        return [{"name": n, "team": u.manifest.team, "kind": u.manifest.kind, "controls": u.controls.model_dump(), "route": u.route.order, "why": u.route.reason}
                for n, u in sorted(gw.usecases.items())]

    @app.post("/v1/chat")
    async def chat(body: ChatIn) -> dict:
        if body.usecase not in gw.usecases:
            raise HTTPException(404, f"unknown use case {body.usecase}")
        try:
            res = await gw.chat(body.usecase, body.customer_id, body.message, body.document)
        except UseCaseFrozen as e:
            raise HTTPException(423, f"{e} is frozen by on-call") from e
        except VendorError as e:
            raise HTTPException(503, str(e)) from e
        return res.as_dict()

    @app.post("/v1/tools/{name}")
    def tool(name: str, body: ToolIn) -> dict:
        if body.usecase not in gw.usecases:
            raise HTTPException(404, f"unknown use case {body.usecase}")
        session = Session(body.usecase, body.customer_id, frozenset(gw.usecases[body.usecase].controls.tools))
        d = gw.registry.authorize(ToolCall(name, body.args, body.idempotency_key), session, gw.record)
        out = {"tool": name, "outcome": d.outcome.value, "reason": d.reason}
        if d.outcome is Outcome.ALLOW and hasattr(gw.record, "execute"):
            out["result"] = gw.record.execute(name, body.args)
        return out

    @app.get("/v1/chargeback")
    def chargeback(by: str = "team") -> dict:
        if by not in ("team", "usecase", "model"):
            raise HTTPException(400, "by must be team, usecase or model")
        return {"by": by, "lines": gw.chargeback.by(by), "total_gbp": round(gw.chargeback.total(), 6)}

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        lines = [f"# TYPE paved_{k}_total counter\npaved_{k}_total {v}" for k, v in gw.counters.items()]
        lines.append(f"# TYPE paved_spend_gbp_total counter\npaved_spend_gbp_total {gw.chargeback.total():.6f}")
        return "\n".join(lines) + "\n"

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(create_app(), host=os.environ.get("PAVED_HOST", "127.0.0.1"), port=int(os.environ.get("PAVED_PORT", "8700")))
