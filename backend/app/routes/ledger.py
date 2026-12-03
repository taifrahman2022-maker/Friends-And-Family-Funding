from datetime import date

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import Expense, Transaction
from ..schemas import ExpenseCreateSchema, LedgerEntrySchema, ReasonSchema, TransferSchema
from ..serializers import expense_dict, txn_dict
from ..services import ledger
from ..utils.audit import audit
from ..utils.auth import FINANCE_ROLES, login_required
from ..utils.dates import today
from ..utils.errors import ApiError

bp = Blueprint("ledger", __name__, url_prefix="/api")


# ---------------- Transactions (ledger) ----------------

@bp.get("/transactions")
@login_required()
def list_transactions():
    q = Transaction.query
    if t := request.args.get("type"):
        q = q.filter_by(txn_type=t)
    if acc := request.args.get("account"):
        q = q.filter_by(account=acc)
    if mid := request.args.get("member_id", type=int):
        q = q.filter_by(member_id=mid)
    if start := request.args.get("from"):
        q = q.filter(Transaction.txn_date >= date.fromisoformat(start))
    if end := request.args.get("to"):
        q = q.filter(Transaction.txn_date <= date.fromisoformat(end))
    rows = q.order_by(Transaction.txn_date.desc(), Transaction.id.desc()).limit(1000).all()
    reversed_ids = {r for (r,) in db.session.query(Transaction.reverses_id).filter(Transaction.reverses_id.isnot(None))}
    return jsonify({
        "balances": ledger.balances(),
        "transactions": [{**txn_dict(t), "is_reversed": t.id in reversed_ids} for t in rows],
    })


@bp.post("/transactions")
@login_required(*FINANCE_ROLES)
def create_entry():
    data = LedgerEntrySchema().load(request.get_json(silent=True) or {})
    direction = data.get("direction") or ("in" if data["txn_type"] == "deposit" else "out")
    txn = ledger.post(txn_type=data["txn_type"], direction=direction, amount=data["amount"],
                      txn_date=data["txn_date"], account=data["account"], description=data["description"],
                      user=g.user)
    audit("ledger_entry", "transaction", txn.id, type=txn.txn_type, direction=direction, amount=txn.amount)
    db.session.commit()
    return jsonify(txn_dict(txn)), 201


@bp.post("/transactions/transfer")
@login_required(*FINANCE_ROLES)
def transfer():
    data = TransferSchema().load(request.get_json(silent=True) or {})
    desc = f"{data['description']} ({data['from_account']} → {data['to_account']})"
    out_leg = ledger.post(txn_type="transfer", direction="out", amount=data["amount"], txn_date=data["txn_date"],
                          account=data["from_account"], description=desc, user=g.user)
    in_leg = ledger.post(txn_type="transfer", direction="in", amount=data["amount"], txn_date=data["txn_date"],
                         account=data["to_account"], description=desc, user=g.user, related_id=out_leg.id)
    audit("transfer", "transaction", out_leg.id, amount=out_leg.amount, frm=data["from_account"], to=data["to_account"])
    db.session.commit()
    return jsonify([txn_dict(out_leg), txn_dict(in_leg)]), 201


@bp.post("/transactions/<int:txn_id>/reverse")
@login_required(*FINANCE_ROLES)
def reverse_entry(txn_id):
    data = ReasonSchema().load(request.get_json(silent=True) or {})
    txn = db.session.get(Transaction, txn_id)
    if txn is None:
        raise ApiError("Transaction not found", 404)
    if txn.txn_type == "contribution":
        raise ApiError("Reverse contributions from the Payments page so member balances stay correct", 409)
    from ..services.investments import entries_for_transaction
    if entries_for_transaction(txn.id):
        raise ApiError("This entry belongs to an investment. Reverse it from the investment's page.", 409)
    created = ledger.reverse(txn, g.user, data["reason"], today())
    expense = Expense.query.filter_by(transaction_id=txn.id).first()
    if expense:
        expense.voided = True
    audit("ledger_reversed", "transaction", txn.id, reason=data["reason"], reversals=[c.reference for c in created])
    db.session.commit()
    return jsonify([txn_dict(c) for c in created]), 201


# ---------------- Expenses ----------------

@bp.get("/expenses")
@login_required()
def list_expenses():
    q = Expense.query
    if year := request.args.get("year", type=int):
        q = q.filter(Expense.expense_date >= date(year, 1, 1), Expense.expense_date <= date(year, 12, 31))
    rows = q.order_by(Expense.expense_date.desc(), Expense.id.desc()).all()
    return jsonify([expense_dict(e) for e in rows])


@bp.post("/expenses")
@login_required(*FINANCE_ROLES)
def create_expense():
    data = ExpenseCreateSchema().load(request.get_json(silent=True) or {})
    if data["expense_date"] > today():
        raise ApiError("Expense date cannot be in the future", 422)
    txn = ledger.post(txn_type="expense", direction="out", amount=data["amount"], txn_date=data["expense_date"],
                      account=data["paid_from"], description=f"Expense ({data['category']}): {data['description']}",
                      user=g.user)
    e = Expense(**data, transaction_id=txn.id, created_by_id=g.user.id)
    db.session.add(e)
    db.session.flush()
    audit("expense_created", "expense", e.id, amount=e.amount, category=e.category, transaction=txn.reference)
    db.session.commit()
    return jsonify(expense_dict(e)), 201
