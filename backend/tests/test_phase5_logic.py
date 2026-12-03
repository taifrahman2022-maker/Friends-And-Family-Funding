from decimal import Decimal

from app.services.finance import investment_position, split_amount, vote_outcome


def test_majority_of_all_members_needed():
    assert vote_outcome(yes=5, no=0, eligible=10) == "open"        # 5 of 10 is not MORE than half
    assert vote_outcome(yes=6, no=0, eligible=10) == "approved"
    assert vote_outcome(yes=5, no=5, eligible=10) == "rejected"    # cannot reach 6 any more
    assert vote_outcome(yes=4, no=1, eligible=10) == "open"


def test_closing_without_majority_rejects():
    assert vote_outcome(yes=5, no=1, eligible=10, closed=True) == "rejected"


def test_custom_threshold_two_thirds():
    assert vote_outcome(yes=6, no=0, eligible=10, threshold_pct=66) == "open"
    assert vote_outcome(yes=7, no=0, eligible=10, threshold_pct=66) == "approved"


def test_equal_split_sums_exactly():
    shares = split_amount(Decimal("1000"), {i: 1 for i in range(3)})
    assert sorted(shares.values()) == [Decimal("333.33"), Decimal("333.33"), Decimal("333.34")]
    assert sum(shares.values()) == Decimal("1000.00")


def test_weighted_split():
    shares = split_amount(Decimal("100"), {"a": Decimal("14000"), "b": Decimal("7000")})
    assert shares == {"a": Decimal("66.67"), "b": Decimal("33.33")}


def test_zero_weights_ignored():
    assert split_amount(Decimal("50"), {"a": 0, "b": 1}) == {"b": Decimal("50.00")}
    assert split_amount(Decimal("0"), {"a": 1}) == {}


def test_investment_position():
    p = investment_position(Decimal("100000"), Decimal("40000"), Decimal("15000"), Decimal("10000"))
    assert p["capital_outstanding"] == Decimal("60000.00")
    assert p["net_cash"] == Decimal("-45000.00")
    assert p["undistributed_profit"] == Decimal("5000.00")
