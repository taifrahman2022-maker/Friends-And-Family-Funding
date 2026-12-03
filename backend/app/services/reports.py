"""Report data. Exports (PDF/Excel) are built from these dicts in exports.py."""
import calendar
from collections import defaultdict
from datetime import date

from ..extensions import db
from ..models import Expense, Member, PaymentSubmission, Transaction
from .contributions import member_summary, monthly_matrix
from .finance import ZERO, money
from .ledger import balance_before, balances


def _flows(start: date, end: date) -> dict:
    rows = (
        db.session.query(Transaction.txn_type, Transaction.direction, db.func.sum(Transaction.amount))
        .filter(Transaction.txn_date >= start, Transaction.txn_date <= end)
        .group_by(Transaction.txn_type, Transaction.direction).all()
    )
    inflow, outflow = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
    for t, d, total in rows:
        (inflow if d == "in" else outflow)[t] += money(total)
    total_in = sum(inflow.values(), ZERO)
    total_out = sum(outflow.values(), ZERO)
    return {"inflow": dict(inflow), "outflow": dict(outflow), "total_in": total_in, "total_out": total_out}


def monthly_report(year: int, month: int, through: date) -> dict:
    start = date(year, month, 1)
    end = date(year, month, calendar.monthrange(year, month)[1])
    opening = balance_before(start)
    flows = _flows(start, end)
    members = []
    for m in Member.query.order_by(Member.full_name).all():
        s = member_summary(m, min(through, start), None)
        this = next((x for x in s["months"] if x["period"] == start.strftime("%Y-%m")), None)
        members.append({
            "member": m.full_name,
            "due": this["amount_due"] if this else ZERO,
            "paid": this["paid"] if this else ZERO,
            "status": this["status"] if this else "not due",
            "total_outstanding": s["outstanding"],
        })
    expenses = Expense.query.filter(Expense.expense_date >= start, Expense.expense_date <= end,
                                    Expense.voided.is_(False)).order_by(Expense.expense_date).all()
    return {
        "title": f"Monthly statement — {calendar.month_name[month]} {year}",
        "period": {"from": start, "to": end},
        "opening_balance": opening,
        **flows,
        "closing_balance": money(opening + flows["total_in"] - flows["total_out"]),
        "members": members,
        "expenses": [{"date": e.expense_date, "category": e.category, "description": e.description,
                      "amount": e.amount} for e in expenses],
    }


def annual_report(year: int, through: date) -> dict:
    start, end = date(year, 1, 1), date(year, 12, 31)
    opening = balance_before(start)
    flows = _flows(start, end)
    members = []
    for m in Member.query.order_by(Member.full_name).all():
        s = member_summary(m, through, year)
        members.append({"member": m.full_name, "expected": s["expected"], "paid": s["paid"],
                        "outstanding": s["outstanding"], "credit": s["credit"]})
    matrix = monthly_matrix(year, through)
    expenses_by_cat = dict(
        (cat, money(total)) for cat, total in
        db.session.query(Expense.category, db.func.sum(Expense.amount))
        .filter(Expense.expense_date >= start, Expense.expense_date <= end, Expense.voided.is_(False))
        .group_by(Expense.category).all()
    )
    return {
        "title": f"Annual statement — {year}",
        "period": {"from": start, "to": end},
        "opening_balance": opening,
        **flows,
        "closing_balance": money(opening + flows["total_in"] - flows["total_out"]),
        "members": members,
        "months": matrix["months"],
        "expenses_by_category": expenses_by_cat,
    }


def dashboard(through: date) -> dict:
    year = through.year
    bal = balances()
    members = Member.query.filter_by(status="active").all()
    summaries = [member_summary(m, through, year) for m in members]
    pending = (db.session.query(db.func.count(PaymentSubmission.id), db.func.coalesce(db.func.sum(PaymentSubmission.amount), 0))
               .filter(PaymentSubmission.status == "pending").one())
    flows = _flows(date(year, 1, 1), date(year, 12, 31))
    recent = Transaction.query.order_by(Transaction.created_at.desc(), Transaction.id.desc()).limit(10).all()
    from ..serializers import txn_dict
    return {
        "as_of": through.strftime("%Y-%m"),
        "available_cash": bal["total"],
        "by_account": bal["by_account"],
        "year": year,
        "expected_ytd": money(sum((s["expected"] for s in summaries), ZERO)),
        "collected_ytd": money(sum((s["paid"] for s in summaries), ZERO)),
        "outstanding_ytd": money(sum((s["outstanding"] for s in summaries), ZERO)),
        "contributions_received_ytd": flows["inflow"].get("contribution", ZERO),
        "expenses_ytd": flows["outflow"].get("expense", ZERO),
        "invested_ytd": flows["outflow"].get("investment_out", ZERO),
        "pending_count": pending[0],
        "pending_amount": money(pending[1]),
        "active_members": len(members),
        "members_behind": [
            {"member_id": s["member_id"], "full_name": s["full_name"], "outstanding": s["outstanding"]}
            for s in summaries if s["outstanding"] > ZERO
        ],
        "monthly": monthly_matrix(year, through)["months"],
        "recent_transactions": [txn_dict(t) for t in recent],
    }
