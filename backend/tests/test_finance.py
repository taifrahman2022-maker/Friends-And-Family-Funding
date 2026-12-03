"""Unit tests for the pure money logic. These run without a database."""
from datetime import date
from decimal import Decimal

import pytest

from app.services.finance import (
    OpenDue, Rule, allocate, annual_expected, build_schedule, due_status,
    expected_for_month, ledger_balance, money, transaction_reference,
)

RULES = [Rule(date(2026, 1, 1), Decimal("1000"), Decimal("2000"), (5, 11))]


def test_normal_month_is_1000():
    assert expected_for_month(date(2026, 3, 1), RULES) == (Decimal("1000.00"), "normal")


@pytest.mark.parametrize("month", [5, 11])
def test_booster_replaces_normal(month):
    assert expected_for_month(date(2026, month, 1), RULES) == (Decimal("2000.00"), "booster")


def test_annual_per_member_is_14000():
    assert annual_expected(2026, RULES) == Decimal("14000.00")


def test_annual_group_is_140000():
    assert annual_expected(2026, RULES) * 10 == Decimal("140000.00")


def test_group_breakdown_matches_plan():
    sched = build_schedule(date(2026, 1, 1), date(2026, 12, 1), RULES)
    normal = sum(a for _, a, k in sched if k == "normal") * 10
    boosters = sum(a for _, a, k in sched if k == "booster") * 10
    assert normal == Decimal("100000.00")
    assert boosters == Decimal("40000.00")


def test_nothing_owed_before_rule_starts():
    assert expected_for_month(date(2025, 12, 1), RULES) is None
    assert build_schedule(date(2025, 10, 1), date(2026, 1, 1), RULES) == [
        (date(2026, 1, 1), Decimal("1000.00"), "normal")
    ]


def test_member_joining_midyear_owes_from_join_month():
    sched = build_schedule(date(2026, 9, 15), date(2026, 12, 1), RULES)
    assert [p.month for p, _, _ in sched] == [9, 10, 11, 12]
    assert sum(a for _, a, _ in sched) == Decimal("5000.00")


def test_rule_change_applies_from_effective_month():
    rules = RULES + [Rule(date(2027, 1, 1), Decimal("1500"), Decimal("3000"))]
    assert expected_for_month(date(2026, 12, 1), rules)[0] == Decimal("1000.00")
    assert expected_for_month(date(2027, 1, 1), rules)[0] == Decimal("1500.00")
    assert annual_expected(2027, rules) == Decimal("21000.00")


def test_partial_payment_goes_to_oldest_month_first():
    dues = [OpenDue(2, date(2026, 2, 1), Decimal("1000")), OpenDue(1, date(2026, 1, 1), Decimal("1000"))]
    res = allocate(Decimal("1500"), dues)
    assert res.allocations == [(1, Decimal("1000.00")), (2, Decimal("500.00"))]
    assert res.leftover == Decimal("0.00")


def test_overpayment_becomes_credit():
    res = allocate(Decimal("2500"), [OpenDue(1, date(2026, 1, 1), Decimal("1000"))])
    assert res.allocations == [(1, Decimal("1000.00"))]
    assert res.leftover == Decimal("1500.00")


def test_allocation_skips_settled_dues():
    dues = [OpenDue(1, date(2026, 1, 1), Decimal("0")), OpenDue(2, date(2026, 2, 1), Decimal("400"))]
    assert allocate(Decimal("400"), dues).allocations == [(2, Decimal("400.00"))]


def test_negative_allocation_rejected():
    with pytest.raises(ValueError):
        allocate(Decimal("-1"), [])


def test_due_status():
    assert due_status(Decimal("1000"), Decimal("0")) == "unpaid"
    assert due_status(Decimal("1000"), Decimal("999.99")) == "partial"
    assert due_status(Decimal("1000"), Decimal("1000")) == "paid"


def test_ledger_balance_and_reversal_cancel_out():
    entries = [("in", Decimal("1000")), ("in", Decimal("2000")), ("out", Decimal("450.50"))]
    assert ledger_balance(entries) == Decimal("2549.50")
    # a reversal of the expense is an equal entry in the opposite direction
    assert ledger_balance(entries + [("in", Decimal("450.50"))]) == Decimal("3000.00")


def test_floats_rejected_for_money():
    with pytest.raises(TypeError):
        money(0.1)
    assert money("0.105") == Decimal("0.11")


def test_transaction_reference_format():
    assert transaction_reference(2026, 42) == "TXN-2026-000042"


def test_collection_window():
    from app.services.finance import collection_window
    w = collection_window(date(2026, 12, 14))
    assert not w["open"] and w["next_open"] == date(2026, 12, 15)
    w = collection_window(date(2026, 12, 15))
    assert w["open"] and w["days_left"] == 16 and w["end"] == date(2026, 12, 30)
    w = collection_window(date(2026, 12, 31))
    assert not w["open"] and w["next_open"] == date(2027, 1, 15)
    w = collection_window(date(2027, 2, 28))  # short month: window ends on the 28th
    assert w["open"] and w["end"] == date(2027, 2, 28) and w["days_left"] == 1


def test_payment_for_a_chosen_month_fills_that_month_first():
    dues = [OpenDue(1, date(2025, 5, 1), Decimal("2000")), OpenDue(2, date(2025, 6, 1), Decimal("1000")),
            OpenDue(3, date(2025, 7, 1), Decimal("1000"))]
    res = allocate(Decimal("1500"), dues, prefer_period=date(2025, 6, 1))
    assert res.allocations == [(2, Decimal("1000.00")), (1, Decimal("500.00"))]
