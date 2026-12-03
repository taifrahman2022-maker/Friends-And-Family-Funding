"""Proposals, voting and investments (database-backed). Pure rules live in finance.py."""
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal

from ..extensions import db
from ..models import Investment, InvestmentTransaction, Member, PaymentSubmission, Proposal, Vote
from ..utils.audit import audit
from ..utils.errors import ApiError
from .finance import ZERO, investment_position, money, split_amount, vote_outcome


def eligible_members() -> list[Member]:
    """Every active member gets one vote, whether or not they have logged in yet."""
    return Member.query.filter_by(status="active").all()


def tally(p: Proposal) -> dict:
    counts = {"yes": 0, "no": 0, "abstain": 0}
    for v in p.votes:
        counts[v.choice] += 1
    return counts


def refresh_status(p: Proposal, today: date) -> bool:
    """Close the proposal if the result is decided or the deadline has passed. Returns True if it changed."""
    if p.status != "open":
        return False
    counts = tally(p)
    eligible = len(eligible_members())
    outcome = vote_outcome(counts["yes"], counts["no"], eligible, p.threshold_pct, closed=today > p.voting_deadline)
    if outcome == "open":
        return False
    p.status = outcome
    p.eligible_count = eligible
    p.decided_at = datetime.now(timezone.utc)
    audit(f"proposal_{outcome}", "proposal", p.id, user_id="system", **counts, eligible=eligible)
    from .notify import notify
    notify(f"proposal_{outcome}", f"Proposal {outcome}: {p.title}",
           f"Yes {counts['yes']}, no {counts['no']}, abstain {counts['abstain']} of {eligible} members.",
           f"/proposals/{p.id}")
    return True


def current_policy(inv: Investment):
    return inv.policies[-1] if inv.policies else None


def position(inv: Investment) -> dict:
    totals = defaultdict(lambda: ZERO)
    for e in inv.entries:
        if not e.voided:
            totals[e.kind] += money(e.amount)
    pos = investment_position(totals["capital_invested"], totals["capital_returned"],
                              totals["profit_received"], totals["profit_distributed"])
    pos.update(
        business_income=totals["business_income"],
        business_expense=totals["business_expense"],
        reported_loss=totals["loss"],
        business_profit=money(totals["business_income"] - totals["business_expense"] - totals["loss"]),
    )
    return pos


def contribution_weights() -> dict[int, Decimal]:
    """Each active member's verified contributions to date — the basis of the 'contribution' policy."""
    active = {m.id for m in eligible_members()}
    rows = (db.session.query(PaymentSubmission.member_id, db.func.sum(PaymentSubmission.amount))
            .filter(PaymentSubmission.status == "verified").group_by(PaymentSubmission.member_id).all())
    return {mid: money(total) for mid, total in rows if mid in active}


def distribution_plan(inv: Investment, amount: Decimal, custom_shares=None) -> dict[int, Decimal]:
    policy = current_policy(inv)
    if policy is None:
        raise ApiError("This investment has no profit-distribution policy", 409)
    if policy.policy == "reinvest":
        raise ApiError("The agreed policy for this business is to reinvest all profits. "
                       "Change the policy through a group vote first.", 409)
    if policy.policy == "equal":
        return split_amount(amount, {m.id: 1 for m in eligible_members()})
    if policy.policy == "contribution":
        weights = contribution_weights()
        if not weights:
            raise ApiError("No verified contributions yet, so shares can't be calculated", 409)
        return split_amount(amount, weights)
    # custom: the treasurer enters each share, which must add up exactly
    if not custom_shares:
        raise ApiError("This business uses a custom agreement. Enter each member's share.", 422)
    plan = {}
    for row in custom_shares:
        try:
            mid, amt = int(row["member_id"]), money(row["amount"])
        except (KeyError, ValueError, TypeError, ArithmeticError):
            raise ApiError("Each share needs a member_id and an amount", 422)
        if amt > ZERO:
            plan[mid] = plan.get(mid, ZERO) + amt
    if sum(plan.values(), ZERO) != money(amount):
        raise ApiError(f"Shares add up to {sum(plan.values(), ZERO)}, not {money(amount)}", 422)
    known = {m.id for m in Member.query.filter(Member.id.in_(list(plan))).all()}
    if set(plan) - known:
        raise ApiError("A share names a member that doesn't exist", 422)
    return plan


def entries_for_transaction(txn_id: int) -> bool:
    """True if a ledger row belongs to an investment (so it must be corrected from the investment page)."""
    from ..models import DistributionShare
    return (InvestmentTransaction.query.filter_by(transaction_id=txn_id).first() is not None
            or DistributionShare.query.filter_by(transaction_id=txn_id).first() is not None)
