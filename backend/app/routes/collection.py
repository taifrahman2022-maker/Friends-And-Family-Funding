"""The monthly collection list (fresh every month), the yearly summary, and automatic reminders."""
from datetime import date

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import AuditLog, ContributionDue, Member, PaymentAllocation, PaymentSubmission
from ..services.contributions import _allocated_by_due, generate_dues, load_rules, member_summary
from ..services.finance import ZERO, add_months, build_schedule, due_status, money
from ..services.notify import notify
from ..utils.audit import audit
from ..utils.auth import can_receive, login_required
from ..utils.dates import collection_window, current_month, parse_month, today
from ..utils.errors import ApiError

bp = Blueprint("collection", __name__, url_prefix="/api")


def maybe_send_window_reminder():
    """Once a month, when the collection window opens, remind everyone who owes money."""
    w = collection_window()
    if not w["open"]:
        return 0
    key = int(today().strftime("%Y%m"))
    if AuditLog.query.filter_by(action="auto_reminder", entity="month", entity_id=key).first():
        return 0
    through = current_month()
    sent = 0
    for m in Member.query.filter_by(status="active").all():
        s = member_summary(m, through)
        if s["outstanding"] > ZERO:
            sent += notify("dues_reminder", f"Payment window is open: ৳{s['outstanding']:,.2f} due",
                           f"Please pay by {w['end']:%d %b} and submit the transaction ID on the Payments page.",
                           f"/members/{m.id}", member_ids=[m.id], email=True)
    audit("auto_reminder", "month", key, user_id="system", sent=sent)
    db.session.commit()
    return sent


def _window_dict():
    w = collection_window()
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in w.items()}


def _paid_by_due(due_ids):
    if not due_ids:
        return {}
    rows = (db.session.query(PaymentAllocation.due_id, db.func.sum(PaymentAllocation.amount))
            .filter(PaymentAllocation.due_id.in_(due_ids)).group_by(PaymentAllocation.due_id).all())
    return {d: money(t) for d, t in rows}


@bp.get("/collection")
@login_required()
def monthly_collection():
    """Who has paid for one month. With no month given it is always the current month,
    so the list starts fresh on the 1st."""
    this_month = current_month()
    try:
        month = parse_month(request.args["month"]) if request.args.get("month") else this_month
    except (ValueError, IndexError):
        raise ApiError("Use month=YYYY-MM")
    if month > add_months(this_month, 12):
        raise ApiError("That month is too far ahead")
    if generate_dues(max(month, this_month)):
        db.session.commit()
    maybe_send_window_reminder()

    dues = {d.member_id: d for d in ContributionDue.query.filter_by(period=month)}
    paid = _paid_by_due([d.id for d in dues.values()])
    next_month = add_months(month, 1)
    rows, expected, collected = [], ZERO, ZERO
    for m in Member.query.order_by(Member.full_name).all():
        d = dues.get(m.id)
        if d is None and m.status != "active":
            continue
        s = member_summary(m, this_month)
        pending = (db.session.query(db.func.count(PaymentSubmission.id), db.func.coalesce(db.func.sum(PaymentSubmission.amount), 0))
                   .filter(PaymentSubmission.member_id == m.id, PaymentSubmission.status == "pending").one())
        last = (PaymentSubmission.query.filter_by(member_id=m.id, status="verified")
                .order_by(PaymentSubmission.paid_on.desc()).first())
        received_this_month = money(
            db.session.query(db.func.coalesce(db.func.sum(PaymentSubmission.amount), 0))
            .filter(PaymentSubmission.member_id == m.id, PaymentSubmission.status == "verified",
                    PaymentSubmission.paid_on >= month, PaymentSubmission.paid_on < next_month).scalar())
        amount_due = money(d.amount_due) if d else ZERO
        p = paid.get(d.id, ZERO) if d else ZERO
        status = "not due" if d is None else due_status(amount_due, p)
        if d is not None and month > this_month and status == "unpaid":
            status = "upcoming"
        expected += amount_due
        collected += p
        rows.append({
            "member_id": m.id, "member": m.full_name, "status": status,
            "kind": d.kind if d else None, "amount_due": amount_due, "paid": p, "remaining": amount_due - p,
            "received_this_month": received_this_month,
            "total_outstanding": s["outstanding"], "credit": s["credit"],
            "pending_count": pending[0], "pending_amount": money(pending[1]),
            "last_paid_on": last.paid_on.isoformat() if last else None,
        })
    order = {"unpaid": 0, "partial": 1, "upcoming": 2, "paid": 3, "not due": 4}
    rows.sort(key=lambda r: (order.get(r["status"], 9), r["member"]))
    w = collection_window()
    return jsonify({
        "month": month.strftime("%Y-%m"), "is_current": month == this_month,
        "window": _window_dict(),
        "can_record": can_receive(g.user) and (g.user.role != "accountant" or w["open"]),
        "totals": {
            "expected": money(expected), "collected": money(collected), "remaining": money(expected - collected),
            "members": len(rows), "paid": sum(r["status"] == "paid" for r in rows),
        },
        "rows": rows,
    })


@bp.get("/summary/yearly")
@login_required()
def yearly_summary():
    """Members × months for one year: what was due, what was paid, what is still owed."""
    this_month = current_month()
    year = request.args.get("year", type=int) or this_month.year
    if generate_dues(this_month):
        db.session.commit()
    rules = load_rules()
    start, end = date(year, 1, 1), date(year, 12, 1)
    dues = ContributionDue.query.filter(ContributionDue.period >= start, ContributionDue.period <= end).all()
    paid = _paid_by_due([d.id for d in dues])
    by_member = {}
    for d in dues:
        by_member.setdefault(d.member_id, {})[d.period.month] = d

    month_totals = {m: {"due": ZERO, "paid": ZERO} for m in range(1, 13)}
    members = []
    for m in Member.query.order_by(Member.full_name).all():
        mine = by_member.get(m.id, {})
        if not mine and m.status != "active":
            continue
        # full-year plan from the rules, including months not generated yet
        plan = {p.month: (amt, kind) for p, amt, kind in build_schedule(max(m.joined_on, start), end, rules)}
        # money paid in advance that isn't attached to a month yet covers the next planned months
        allocated_all = sum(_allocated_by_due(m.id).values(), ZERO)
        verified = money(db.session.query(db.func.coalesce(db.func.sum(PaymentSubmission.amount), 0))
                         .filter(PaymentSubmission.member_id == m.id, PaymentSubmission.status == "verified").scalar())
        spare = max(verified - allocated_all, ZERO)
        months, due_to_date, paid_total = [], ZERO, ZERO
        for mo in range(1, 13):
            period = date(year, mo, 1)
            d = mine.get(mo)
            if d is not None:
                amt, p = money(d.amount_due), paid.get(d.id, ZERO)
                kind = d.kind
            elif mo in plan:
                amt, kind = plan[mo]
                p = min(spare, amt) if period > this_month else ZERO
                spare -= p
            else:
                months.append(None)
                continue
            status = due_status(amt, p)
            if period > this_month and status == "unpaid":
                status = "upcoming"
            if period <= this_month:
                due_to_date += amt
                month_totals[mo]["due"] += amt
            paid_total += p
            month_totals[mo]["paid"] += p
            months.append({"amount_due": amt, "paid": p, "status": status, "kind": kind})
        year_plan = money(sum((a for a, _ in plan.values()), ZERO))
        paid_to_date = money(sum((x["paid"] for i, x in enumerate(months)
                                  if x and date(year, i + 1, 1) <= this_month), ZERO))
        members.append({
            "member_id": m.id, "member": m.full_name, "months": months,
            "year_total": year_plan, "due_to_date": money(due_to_date), "paid": money(paid_total),
            "outstanding_to_date": money(due_to_date - paid_to_date),
            "remaining_for_year": money(year_plan - paid_total),
        })
    return jsonify({
        "year": year, "current_month": this_month.strftime("%Y-%m"),
        "members": members,
        "month_totals": [{"month": f"{year}-{mo:02d}", **v} for mo, v in month_totals.items()],
        "totals": {
            "year_total": money(sum((x["year_total"] for x in members), ZERO)),
            "due_to_date": money(sum((x["due_to_date"] for x in members), ZERO)),
            "paid": money(sum((x["paid"] for x in members), ZERO)),
            "outstanding_to_date": money(sum((x["outstanding_to_date"] for x in members), ZERO)),
        },
    })
