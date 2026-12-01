import pytest

from paved.core.record import demo_record
from paved.core.tools import Outcome, Session, ToolCall, ToolRegistry


@pytest.fixture()
def reg(cfg):
    return ToolRegistry.from_config(cfg)


S = Session("fee-refund", "cust-1", frozenset({"get_transfer", "refund_fee"}))


def test_scope_not_granted(reg):
    d = reg.authorize(ToolCall("update_payout_recipient", {"transfer_id": "4417123456789012", "iban": "x"}), S, demo_record())
    assert d.outcome is Outcome.DENY and "not granted" in d.reason


def test_customer_binding(reg):
    d = reg.authorize(ToolCall("get_transfer", {"transfer_id": "9900112233445566"}), S, demo_record())
    assert d.outcome is Outcome.DENY and "another customer" in d.reason


def test_refund_ceiling_comes_from_the_ledger(reg):
    rec = demo_record()
    assert reg.authorize(ToolCall("refund_fee", {"transfer_id": "4417123456789012", "amount_gbp": 6.20}), S, rec).allowed
    d = reg.authorize(ToolCall("refund_fee", {"transfer_id": "4417123456789012", "amount_gbp": 6.21}), S, rec)
    assert d.outcome is Outcome.DENY and "exceeds" in d.reason


def test_precondition_and_limits(reg):
    rec = demo_record()
    d = reg.authorize(ToolCall("refund_fee", {"transfer_id": "4417123456789013", "amount_gbp": 1}), S, rec)
    assert d.outcome is Outcome.DENY and "refund_eligible" in d.reason
    d = reg.authorize(ToolCall("refund_fee", {"transfer_id": "4417123456789012", "amount_gbp": 500}), S, rec)
    assert d.outcome is Outcome.DENY and "per-call limit" in d.reason


def test_approval_above_threshold(reg):
    rec = demo_record()
    rec.transfers["4417123456789012"].fee_gbp = 40
    d = reg.authorize(ToolCall("refund_fee", {"transfer_id": "4417123456789012", "amount_gbp": 30}), S, rec)
    assert d.outcome is Outcome.HOLD


def test_account_changes_always_need_a_person(reg):
    s = Session("payout-change", "cust-1", frozenset({"update_payout_recipient"}))
    d = reg.authorize(ToolCall("update_payout_recipient", {"transfer_id": "4417123456789012", "iban": "x"}), s, demo_record())
    assert d.outcome is Outcome.HOLD


def test_idempotency_never_pays_twice(reg):
    rec = demo_record()
    call = ToolCall("refund_fee", {"transfer_id": "4417123456789012", "amount_gbp": 6.2}, idempotency_key="k1")
    assert reg.authorize(call, S, rec).allowed
    second = reg.authorize(call, S, rec)
    assert second.outcome is Outcome.DENY and "duplicate" in second.reason
