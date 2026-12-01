import pytest
from pydantic import ValidationError

from paved.core.manifest import Manifest, derive_controls, from_template, load_template
from paved.paths import TEMPLATES


@pytest.mark.parametrize("kind,tier,external", [("fee_refund", "high", True), ("payout_change", "high", True), ("doc_summary", "high", False),
                                                ("transfer_status", "medium", True), ("support_answer", "medium", True), ("ops_triage", "medium", True)])
def test_templates_get_the_right_controls(cfg, kind, tier, external):
    m = from_template(load_template(TEMPLATES / f"{kind}.yaml"), name="x-case", team="t", owners=["a@example.com"], budget=100)
    c = derive_controls(m, cfg)
    assert c.tier == tier and c.external_models_allowed is external
    assert c.golden_min == cfg["risk_tiers"][tier]["golden_min"]


def test_owners_must_be_pageable():
    with pytest.raises(ValidationError):
        Manifest(name="x-case", team="t", kind="ops_triage", purpose="summarise logs for ops", data_classes=["public"], monthly_budget_gbp=10, owners=["bob"])


def test_unknown_tool_is_rejected(cfg):
    m = Manifest(name="x-case", team="t", kind="ops_triage", purpose="summarise logs for ops", data_classes=["public"], tools=["wire_money"],
                 monthly_budget_gbp=10, owners=["a@example.com"])
    with pytest.raises(ValueError):
        derive_controls(m, cfg)


def test_public_only_is_low_risk(cfg):
    m = Manifest(name="x-case", team="t", kind="ops_triage", purpose="summarise logs for ops", data_classes=["public"], monthly_budget_gbp=10, owners=["a@example.com"])
    c = derive_controls(m, cfg)
    assert c.tier == "low" and not c.redact_before_external
