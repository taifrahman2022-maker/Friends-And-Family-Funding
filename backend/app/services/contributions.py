"""Dues generation, payment allocation and member summaries (database-backed)."""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from ..extensions import db
from ..models import ContributionDue, ContributionRule, Member, PaymentAllocation, PaymentSubmission
from .finance import ZERO, OpenDue, Rule, allocate, build_schedule, due_status, money


def load_rules() -> list[Rule]:
    return [
        Rule(
            effective_from=r.effective_from,
            normal_amount=Decimal(r.normal_amount),
            booster_amount=Decimal(r.booster_amount),
            booster_months=tuple(int(m) for m in r.booster_months.split(",") if m.strip()),
        )
        for r in ContributionRule.query.order_by(ContributionRule.effective_from).all()
    ]


def generate_dues(through: date, member_ids: list[int] | None = None) -> int:
    """Create any missing monthly dues up to and including `through`. Safe to run repeatedly."""
    rules = load_rules()
    if not rules:
        return 0
    q = Member.query.filter_by(status="active")
    if member_ids:
        q = q.filter(Member.id.in_(member_ids))
    created = 0
    touched = []
    for member in q.all():
        existing = {d.period for d in ContributionDue.query.filter_by(member_id=member.id)}
        new_rows = [
            ContributionDue(member_id=member.id, period=period, amount_due=amount, kind=kind)
            for period, amount, kind in build_schedule(member.joined_on, through, rules)
            if period not in existing
        ]
        if new_rows:
            db.session.add_all(new_rows)
            created += len(new_rows)
            touched.append(member.id)
    db.session.flush()
    for member_id in touched:
        reallocate_member(member_id)  # applies any advance credit to the new months
    return created


def _allocated_by_due(member_id: int) -> dict[int, Decimal]:
    rows = (
        db.session.query(PaymentAllocation.due_id, db.func.sum(PaymentAllocation.amount))
        .join(ContributionDue, ContributionDue.id == PaymentAllocation.due_id)
        .filter(ContributionDue.member_id == member_id)
        .group_by(PaymentAllocation.due_id)
        .all()
    )
    return {due_id: money(total) for due_id, total in rows}


def reallocate_member(member_id: int) -> None:
    """Apply every verified-but-unallocated amount to this member's open dues, oldest first."""
    allocated = _allocated_by_due(member_id)
    open_dues = [
        OpenDue(d.id, d.period, money(d.amount_due) - allocated.get(d.id, ZERO))
        for d in ContributionDue.query.filter_by(member_id=member_id).order_by(ContributionDue.period)
    ]
    payments = (
        PaymentSubmission.query.filter_by(member_id=member_id, status="verified")
        .order_by(PaymentSubmission.paid_on, PaymentSubmission.id)
        .all()
    )
    used = dict(
        db.session.query(PaymentAllocation.submission_id, db.func.sum(PaymentAllocation.amount))
        .filter(PaymentAllocation.submission_id.in_([p.id for p in payments] or [0]))
        .group_by(PaymentAllocation.submission_id)
        .all()
    )
    # payments recorded for a particular month go first, so that month is filled before older gaps
    payments.sort(key=lambda p: (p.for_period is None, p.paid_on, p.id))
    for p in payments:
        leftover = money(p.amount) - money(used.get(p.id) or 0)
        if leftover <= ZERO:
            continue
        result = allocate(leftover, open_dues, prefer_period=p.for_period)
        for due_id, amount in result.allocations:
            db.session.add(PaymentAllocation(submission_id=p.id, due_id=due_id, amount=amount))
            for od in open_dues:
                if od.due_id == due_id:
                    od.outstanding -= amount
    db.session.flush()


def member_summary(member: Member, through: date, year: int | None = None) -> dict:
    """Expected vs paid for one member up to `through` (optionally one calendar year).

    Months after `through` that were generated in advance are listed as 'upcoming';
    money already allocated to them still counts as advance credit, not as paid.
    """
    allocated = _allocated_by_due(member.id)
    q = ContributionDue.query.filter(ContributionDue.member_id == member.id)
    if year:
        q = q.filter(ContributionDue.period >= date(year, 1, 1), ContributionDue.period <= date(year, 12, 1))
    months = []
    expected = paid = ZERO
    for d in q.order_by(ContributionDue.period):
        p = allocated.get(d.id, ZERO)
        upcoming = d.period > through
        if not upcoming:
            expected += money(d.amount_due)
            paid += p
        status = due_status(d.amount_due, p)
        if upcoming and status == "unpaid":
            status = "upcoming"
        months.append({
            "due_id": d.id, "period": d.period.strftime("%Y-%m"), "kind": d.kind,
            "amount_due": money(d.amount_due), "paid": p,
            "outstanding": money(d.amount_due) - p, "status": status, "upcoming": upcoming,
        })

    verified_total = money(
        db.session.query(db.func.coalesce(db.func.sum(PaymentSubmission.amount), 0))
        .filter(PaymentSubmission.member_id == member.id, PaymentSubmission.status == "verified").scalar()
    )
    pending = (
        db.session.query(db.func.coalesce(db.func.sum(PaymentSubmission.amount), 0),
                         db.func.count(PaymentSubmission.id))
        .filter(PaymentSubmission.member_id == member.id, PaymentSubmission.status == "pending").one()
    )
    due_periods = dict(
        db.session.query(ContributionDue.id, ContributionDue.period).filter(ContributionDue.member_id == member.id).all()
    )
    allocated_to_date = sum((amt for due_id, amt in allocated.items() if due_periods.get(due_id, through) <= through), ZERO)
    return {
        "member_id": member.id,
        "full_name": member.full_name,
        "expected": money(expected),
        "paid": money(paid),
        "outstanding": money(expected - paid),
        "credit": money(verified_total - allocated_to_date),  # paid in advance (future months or not yet allocated)
        "verified_total": verified_total,
        "pending_amount": money(pending[0]),
        "pending_count": pending[1],
        "months": months,
    }


def monthly_matrix(year: int, through: date) -> dict:
    """Expected vs collected per month for the whole group (accrual view, by due period)."""
    dues = ContributionDue.query.filter(
        ContributionDue.period >= date(year, 1, 1), ContributionDue.period <= min(date(year, 12, 1), through)
    ).all()
    paid_by_due = defaultdict(lambda: ZERO)
    if dues:
        for due_id, total in (
            db.session.query(PaymentAllocation.due_id, db.func.sum(PaymentAllocation.amount))
            .filter(PaymentAllocation.due_id.in_([d.id for d in dues]))
            .group_by(PaymentAllocation.due_id)
        ):
            paid_by_due[due_id] = money(total)
    months = {m: {"expected": ZERO, "collected": ZERO} for m in range(1, 13)}
    for d in dues:
        months[d.period.month]["expected"] += money(d.amount_due)
        months[d.period.month]["collected"] += paid_by_due[d.id]
    return {
        "year": year,
        "months": [{"month": f"{year}-{m:02d}", **v} for m, v in months.items()],
    }


def recompute_dues() -> list[int]:
    """Bring already-created dues in line with the current rules (used after a rule correction).

    Returns the members whose dues changed; their payments are re-matched to months from scratch.
    """
    from .finance import expected_for_month
    rules = load_rules()
    touched = set()
    for d in ContributionDue.query.all():
        exp = expected_for_month(d.period, rules)
        if exp is None:
            continue
        amount, kind = exp
        if money(d.amount_due) != amount or d.kind != kind:
            d.amount_due, d.kind = amount, kind
            touched.add(d.member_id)
    db.session.flush()
    for member_id in touched:
        due_ids = [d.id for d in ContributionDue.query.filter_by(member_id=member_id)]
        PaymentAllocation.query.filter(PaymentAllocation.due_id.in_(due_ids or [0])).delete(synchronize_session=False)
        db.session.flush()
        reallocate_member(member_id)
    return sorted(touched)
