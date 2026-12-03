"""Business investments: capital, returns, business results, profit distribution."""
from decimal import Decimal

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import (DistributionShare, Investment, InvestmentPolicy, InvestmentTransaction, Member,
                      Proposal, Transaction)
from ..schemas import (DistributionSchema, InvestmentCreateSchema, InvestmentEntrySchema,
                       InvestmentUpdateSchema, PolicyChangeSchema, ReasonSchema)
from ..services import ledger
from ..services.finance import ZERO, money
from ..services.investments import current_policy, distribution_plan, position
from ..utils.audit import audit
from ..utils.auth import FINANCE_ROLES, login_required
from ..utils.dates import today
from ..utils.errors import ApiError

bp = Blueprint("investments", __name__, url_prefix="/api/investments")

# Which investment entries move group money, and how they appear in the ledger
CASH_KINDS = {
    "capital_invested": ("investment_out", "out"),
    "capital_returned": ("investment_return", "in"),
    "profit_received": ("investment_return", "in"),
}
KIND_LABEL = {
    "capital_invested": "Capital invested", "capital_returned": "Capital returned",
    "profit_received": "Profit received", "profit_distributed": "Profit distributed",
    "business_income": "Business income", "business_expense": "Business expense", "loss": "Loss",
}


def policy_dict(p: InvestmentPolicy | None):
    if p is None:
        return None
    return {"id": p.id, "policy": p.policy, "notes": p.notes, "effective_from": p.effective_from,
            "proposal_id": p.proposal_id, "created_at": p.created_at}


def entry_dict(e: InvestmentTransaction) -> dict:
    txn = db.session.get(Transaction, e.transaction_id) if e.transaction_id else None
    return {
        "id": e.id, "kind": e.kind, "label": KIND_LABEL[e.kind], "amount": e.amount, "txn_date": e.txn_date,
        "description": e.description, "document_url": e.document_url, "voided": e.voided,
        "reference": txn.reference if txn else None, "moves_cash": e.kind in CASH_KINDS or e.kind == "profit_distributed",
        "shares": [{"member_id": s.member_id, "member": s.member.full_name, "amount": s.amount} for s in e.shares],
    }


def investment_dict(inv: Investment, detail: bool = False) -> dict:
    d = {
        "id": inv.id, "name": inv.name, "status": inv.status, "start_date": inv.start_date,
        "group_ownership_pct": inv.group_ownership_pct, "proposal_id": inv.proposal_id,
        "approved_amount": inv.proposal.amount_requested if inv.proposal else None,
        "policy": policy_dict(current_policy(inv)), "position": position(inv),
    }
    if detail:
        d.update(
            description=inv.description, partners=inv.partners, agreement_url=inv.agreement_url,
            policies=[policy_dict(p) for p in inv.policies],
            entries=[entry_dict(e) for e in sorted(inv.entries, key=lambda e: (e.txn_date, e.id), reverse=True)],
        )
    return d


def _get(iid: int) -> Investment:
    inv = db.session.get(Investment, iid)
    if inv is None:
        raise ApiError("Investment not found", 404)
    return inv


def _approved_proposal(pid: int) -> Proposal:
    p = db.session.get(Proposal, pid)
    if p is None or p.status != "approved":
        raise ApiError("That proposal has not been approved by a group vote", 409)
    return p


@bp.get("")
@login_required()
def list_investments():
    rows = Investment.query.order_by(Investment.start_date.desc()).all()
    return jsonify([investment_dict(i) for i in rows])


@bp.post("")
@login_required(*FINANCE_ROLES)
def create_investment():
    data = InvestmentCreateSchema().load(request.get_json(silent=True) or {})
    p = _approved_proposal(data["proposal_id"])
    if p.kind != "investment":
        raise ApiError("Choose an approved investment proposal", 409)
    if Investment.query.filter_by(proposal_id=p.id).first():
        raise ApiError("An investment already exists for this proposal", 409)
    inv = Investment(
        proposal_id=p.id, name=data.get("name") or p.business_name, description=data.get("description") or p.description,
        partners=data.get("partners"), group_ownership_pct=data.get("group_ownership_pct"),
        agreement_url=data.get("agreement_url"), start_date=data["start_date"], created_by_id=g.user.id,
    )
    db.session.add(inv)
    db.session.flush()
    # The profit-sharing agreement the group voted for is stored with the investment.
    db.session.add(InvestmentPolicy(investment_id=inv.id, policy=p.distribution_policy, notes=p.policy_notes,
                                    effective_from=data["start_date"], proposal_id=p.id, created_by_id=g.user.id))
    audit("investment_created", "investment", inv.id, proposal_id=p.id, name=inv.name, policy=p.distribution_policy)
    db.session.commit()
    return jsonify(investment_dict(inv, detail=True)), 201


@bp.get("/<int:iid>")
@login_required()
def get_investment(iid):
    return jsonify(investment_dict(_get(iid), detail=True))


@bp.patch("/<int:iid>")
@login_required(*FINANCE_ROLES)
def update_investment(iid):
    inv = _get(iid)
    data = InvestmentUpdateSchema().load(request.get_json(silent=True) or {})
    before = {k: getattr(inv, k) for k in data}
    for k, v in data.items():
        setattr(inv, k, v)
    audit("investment_updated", "investment", inv.id, before=before, after=data)
    db.session.commit()
    return jsonify(investment_dict(inv, detail=True))


@bp.post("/<int:iid>/entries")
@login_required(*FINANCE_ROLES)
def add_entry(iid):
    inv = _get(iid)
    data = InvestmentEntrySchema().load(request.get_json(silent=True) or {})
    if data["txn_date"] > today():
        raise ApiError("Date cannot be in the future", 422)
    amount, kind = money(data["amount"]), data["kind"]
    pos = position(inv)
    if kind == "capital_invested":
        if inv.status != "active":
            raise ApiError("This investment is closed", 409)
        approved = money(inv.proposal.amount_requested) if inv.proposal and inv.proposal.amount_requested else None
        if approved is not None and pos["invested"] + amount > approved:
            raise ApiError(f"The group approved {approved} for this business and {pos['invested']} is already "
                           "invested. Investing more needs a new approved proposal.", 409)
        if ledger.balances()["by_account"][data["account"]] < amount:
            raise ApiError(f"Not enough money in the {data['account']} account for this payment", 409)
    if kind == "capital_returned" and amount > pos["capital_outstanding"]:
        raise ApiError(f"Only {pos['capital_outstanding']} of capital is still outstanding. "
                       "Record anything above that as profit received.", 409)
    entry = InvestmentTransaction(investment_id=inv.id, kind=kind, amount=amount, txn_date=data["txn_date"],
                                  description=data.get("description"), document_url=data.get("document_url"),
                                  created_by_id=g.user.id)
    if kind in CASH_KINDS:
        txn_type, direction = CASH_KINDS[kind]
        txn = ledger.post(txn_type=txn_type, direction=direction, amount=amount, txn_date=data["txn_date"],
                          account=data["account"], user=g.user,
                          description=f"{KIND_LABEL[kind]}: {inv.name}" + (f" — {data['description']}" if data.get("description") else ""))
        entry.transaction_id = txn.id
    db.session.add(entry)
    db.session.flush()
    audit("investment_entry", "investment", inv.id, kind=kind, amount=amount, entry_id=entry.id)
    db.session.commit()
    return jsonify(investment_dict(inv, detail=True)), 201


@bp.get("/<int:iid>/distribution-preview")
@login_required()
def preview(iid):
    inv = _get(iid)
    try:
        amount = money(request.args.get("amount", "0"))
    except ArithmeticError:
        raise ApiError("Enter an amount")
    plan = distribution_plan(inv, amount)
    names = {m.id: m.full_name for m in Member.query.filter(Member.id.in_(list(plan) or [0]))}
    return jsonify({
        "policy": policy_dict(current_policy(inv)), "amount": amount,
        "available": position(inv)["undistributed_profit"],
        "shares": [{"member_id": k, "member": names.get(k), "amount": v} for k, v in sorted(plan.items(), key=lambda x: names.get(x[0], ""))],
    })


@bp.post("/<int:iid>/distribute")
@login_required(*FINANCE_ROLES)
def distribute(iid):
    inv = _get(iid)
    data = DistributionSchema().load(request.get_json(silent=True) or {})
    amount = money(data["amount"])
    available = position(inv)["undistributed_profit"]
    if amount > available:
        raise ApiError(f"Only {available} of received profit has not been distributed yet", 409)
    if ledger.balances()["by_account"][data["account"]] < amount:
        raise ApiError(f"Not enough money in the {data['account']} account", 409)
    plan = distribution_plan(inv, amount, data.get("shares"))
    entry = InvestmentTransaction(investment_id=inv.id, kind="profit_distributed", amount=amount,
                                  txn_date=data["txn_date"], description=data.get("description"), created_by_id=g.user.id)
    db.session.add(entry)
    db.session.flush()
    policy = current_policy(inv).policy
    for member_id, share in plan.items():
        txn = ledger.post(txn_type="withdrawal", direction="out", amount=share, txn_date=data["txn_date"],
                          account=data["account"], member_id=member_id, user=g.user,
                          description=f"Profit share from {inv.name} ({policy} policy)")
        db.session.add(DistributionShare(entry_id=entry.id, member_id=member_id, amount=share, transaction_id=txn.id))
    from ..services.notify import notify
    notify("profit_distributed", f"Profit share from {inv.name}", "Your share has been paid out. See the investment page.",
           f"/investments/{inv.id}", member_ids=list(plan))
    audit("profit_distributed", "investment", inv.id, amount=amount, policy=policy,
          shares={str(k): v for k, v in plan.items()})
    db.session.commit()
    return jsonify(investment_dict(inv, detail=True)), 201


@bp.post("/<int:iid>/entries/<int:eid>/reverse")
@login_required(*FINANCE_ROLES)
def reverse_entry(iid, eid):
    data = ReasonSchema().load(request.get_json(silent=True) or {})
    inv = _get(iid)
    entry = db.session.get(InvestmentTransaction, eid)
    if entry is None or entry.investment_id != inv.id:
        raise ApiError("Entry not found", 404)
    if entry.voided:
        raise ApiError("This entry has already been reversed", 409)
    pos = position(inv)
    if entry.kind == "profit_received" and pos["undistributed_profit"] - money(entry.amount) < ZERO:
        raise ApiError("Some of this profit has already been distributed. Reverse the distribution first.", 409)
    if entry.kind == "capital_invested" and pos["capital_outstanding"] - money(entry.amount) < ZERO:
        raise ApiError("Capital has already been returned against this. Reverse the return first.", 409)
    txn_ids = [entry.transaction_id] if entry.transaction_id else [s.transaction_id for s in entry.shares]
    refs = []
    for tid in txn_ids:
        for r in ledger.reverse(db.session.get(Transaction, tid), g.user, data["reason"], today()):
            refs.append(r.reference)
    entry.voided = True
    audit("investment_entry_reversed", "investment", inv.id, entry_id=entry.id, reason=data["reason"], reversals=refs)
    db.session.commit()
    return jsonify(investment_dict(inv, detail=True))


@bp.post("/<int:iid>/policy")
@login_required(*FINANCE_ROLES)
def change_policy(iid):
    """A new profit-sharing agreement needs its own approved proposal. The old one stays on record."""
    inv = _get(iid)
    data = PolicyChangeSchema().load(request.get_json(silent=True) or {})
    _approved_proposal(data["proposal_id"])
    if data["policy"] == "custom" and not data.get("notes"):
        raise ApiError("Describe the custom agreement", 422)
    p = InvestmentPolicy(investment_id=inv.id, policy=data["policy"], notes=data.get("notes"),
                         effective_from=data["effective_from"], proposal_id=data["proposal_id"], created_by_id=g.user.id)
    db.session.add(p)
    db.session.flush()
    audit("investment_policy_changed", "investment", inv.id, policy=p.policy, proposal_id=p.proposal_id)
    db.session.commit()
    return jsonify(investment_dict(inv, detail=True)), 201
