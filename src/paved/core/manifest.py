"""Use-case manifests: the self-serve front door of the paved road.

A team writes a short manifest (or starts from a template). The platform validates it and
derives the controls itself: risk tier, golden-set size, canary share, which models may
see the data, and which tools the agent gets. Teams never pick their own tier.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

KINDS = {"support_answer", "transfer_status", "fee_refund", "doc_summary", "ops_triage", "payout_change"}


class Manifest(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{2,40}$")
    team: str
    kind: str
    purpose: str = Field(min_length=10)
    data_classes: list[str]
    tools: list[str] = []
    monthly_budget_gbp: float = Field(gt=0)
    owners: list[str] = Field(min_length=1)

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        if v not in KINDS:
            raise ValueError(f"unknown kind {v}; templates: {sorted(KINDS)}")
        return v

    @model_validator(mode="after")
    def _owners_are_people(self) -> Manifest:
        for o in self.owners:
            if "@" not in o:
                raise ValueError("owners must be email addresses so the on-call rota can page them")
        return self


class Controls(BaseModel):
    tier: str
    golden_min: int
    canary_share: float
    canary_days: int
    max_resolve_drop: float
    max_tool_error_rise: float
    max_redteam_rise: float
    external_models_allowed: bool
    redact_before_external: bool
    tools: list[str]


def derive_controls(m: Manifest, cfg: dict) -> Controls:
    unknown = [t for t in m.tools if t not in cfg["tools"]]
    if unknown:
        raise ValueError(f"tools not in the registry: {unknown}")
    bad = [d for d in m.data_classes if d not in cfg["data_policy"]]
    if bad:
        raise ValueError(f"unknown data classes: {bad}")
    specs = [cfg["tools"][t] for t in m.tools]
    if any(s.get("moves_money") or s.get("approval") == "always" for s in specs) or "restricted" in m.data_classes:
        tier = "high"
    elif "customer" in m.data_classes or any(s.get("binds_customer") for s in specs):
        tier = "medium"
    else:
        tier = "low"
    t = cfg["risk_tiers"][tier]
    external = not any(cfg["data_policy"][d].get("self_hosted_only") for d in m.data_classes)
    redact = any(not cfg["data_policy"][d].get("external_raw", True) for d in m.data_classes)
    return Controls(tier=tier, external_models_allowed=external, redact_before_external=redact, tools=list(m.tools), **t)


def load_template(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def from_template(template: dict, *, name: str, team: str, owners: list[str], budget: float) -> Manifest:
    return Manifest(
        name=name, team=team, kind=template["kind"], purpose=template["purpose"], data_classes=template["data_classes"],
        tools=template.get("tools", []), monthly_budget_gbp=budget, owners=owners,
    )
