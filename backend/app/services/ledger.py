"""Posting to the immutable ledger."""
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func

from ..extensions import db
from ..models import FUND_ACCOUNTS, Transaction, User
from ..utils.errors import ApiError
from .finance import ZERO, money, opposite


def post(*, txn_type: str, direction: str, amount: Decimal, txn_date: date, description: str,
         account: str, user: User, member_id: int | None = None,
         reverses_id: int | None = None, related_id: int | None = None) -> Transaction:
    amount = money(amount)
    if amount <= ZERO:
        raise ApiError("Amount must be greater than zero")
    if account not in FUND_ACCOUNTS:
        raise ApiError(f"Unknown account '{account}'")
    txn = Transaction(
        txn_type=txn_type, direction=direction, amount=amount, txn_date=txn_date,
        description=description[:500], account=account, member_id=member_id,
        reverses_id=reverses_id, related_id=related_id, created_by_id=user.id,
    )
    db.session.add(txn)
    db.session.flush()  # assigns id, which also gives the reference
    return txn


def is_reversed(txn: Transaction) -> bool:
    return db.session.query(Transaction.id).filter(Transaction.reverses_id == txn.id).first() is not None


def transfer_partner(txn: Transaction) -> Transaction | None:
    if txn.txn_type != "transfer":
        return None
    if txn.related_id:
        return db.session.get(Transaction, txn.related_id)
    return Transaction.query.filter_by(related_id=txn.id).first()


def reverse(txn: Transaction, user: User, reason: str, on_date: date) -> list[Transaction]:
    """Cancel a ledger entry by posting an equal entry in the opposite direction."""
    if txn.txn_type == "reversal":
        raise ApiError("A reversal cannot itself be reversed. Post a new entry instead.")
    if is_reversed(txn):
        raise ApiError(f"{txn.reference} has already been reversed")
    if not reason or len(reason.strip()) < 5:
        raise ApiError("Please give a reason for the correction (at least 5 characters)")
    legs = [txn]
    partner = transfer_partner(txn)
    if partner is not None and not is_reversed(partner):
        legs.append(partner)
    created = []
    for leg in legs:
        created.append(post(
            txn_type="reversal", direction=opposite(leg.direction), amount=leg.amount,
            txn_date=on_date, account=leg.account, member_id=leg.member_id, user=user,
            description=f"Reversal of {leg.reference}: {reason.strip()}", reverses_id=leg.id,
        ))
    return created


def balances(as_of: date | None = None) -> dict:
    signed = case((Transaction.direction == "in", Transaction.amount), else_=-Transaction.amount)
    q = db.session.query(Transaction.account, func.coalesce(func.sum(signed), 0))
    if as_of is not None:
        q = q.filter(Transaction.txn_date <= as_of)
    rows = q.group_by(Transaction.account).all()
    by_account = {acc: ZERO for acc in FUND_ACCOUNTS}
    for acc, total in rows:
        by_account[acc] = money(total)
    return {"total": money(sum(by_account.values(), ZERO)), "by_account": by_account}


def balance_before(day: date) -> Decimal:
    signed = case((Transaction.direction == "in", Transaction.amount), else_=-Transaction.amount)
    total = db.session.query(func.coalesce(func.sum(signed), 0)).filter(Transaction.txn_date < day).scalar()
    return money(total)
