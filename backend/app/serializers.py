from .models import AuditLog, Expense, Member, PaymentSubmission, Transaction, User


def user_dict(u: User) -> dict:
    return {
        "id": u.id, "email": u.email, "role": u.role, "is_active": u.is_active,
        "member_id": u.member_id, "member_name": u.member.full_name if u.member else None,
        "last_login_at": u.last_login_at,
    }


def member_dict(m: Member, include_private: bool = True) -> dict:
    d = {
        "id": m.id, "full_name": m.full_name, "joined_on": m.joined_on, "is_founding": m.is_founding,
        "status": m.status, "has_login": m.user is not None, "user_id": m.user.id if m.user else None,
        "login_email": m.user.email if m.user else None,
        "role": m.user.role if m.user else None,
        "phone": m.phone, "email": m.email,  # contact details are shared within the group
    }
    if include_private:
        d.update(address=m.address, notes=m.notes)
    return d


def payment_dict(p: PaymentSubmission) -> dict:
    return {
        "id": p.id, "member_id": p.member_id, "member_name": p.member.full_name,
        "amount": p.amount, "paid_on": p.paid_on, "method": p.method, "reference": p.reference,
        "for_period": p.for_period.strftime("%Y-%m") if p.for_period else None,
        "receipt_url": p.receipt_url, "receipt_document_id": p.receipt_document_id, "note": p.note, "status": p.status,
        "submitted_by": p.submitted_by.email, "verified_by": p.verified_by.email if p.verified_by else None,
        "verified_at": p.verified_at, "rejection_reason": p.rejection_reason,
        "transaction_id": p.transaction_id, "created_at": p.created_at,
        "edited_at": p.edited_at, "edited_by": p.edited_by.email if p.edited_by else None,
        "allocations": [
            {"period": a.due.period.strftime("%Y-%m"), "amount": a.amount} for a in p.allocations
        ],
    }


def txn_dict(t: Transaction) -> dict:
    return {
        "id": t.id, "reference": t.reference, "txn_date": t.txn_date, "txn_type": t.txn_type,
        "direction": t.direction, "account": t.account, "amount": t.amount, "description": t.description,
        "member_id": t.member_id, "member_name": t.member.full_name if t.member else None,
        "reverses_id": t.reverses_id, "related_id": t.related_id,
        "created_by": t.created_by.email, "created_at": t.created_at,
    }


def expense_dict(e: Expense) -> dict:
    return {
        "id": e.id, "expense_date": e.expense_date, "category": e.category, "amount": e.amount,
        "description": e.description, "paid_from": e.paid_from, "receipt_url": e.receipt_url,
        "transaction_id": e.transaction_id, "reference": e.transaction.reference, "voided": e.voided,
        "created_at": e.created_at,
    }


def audit_dict(a: AuditLog) -> dict:
    return {
        "id": a.id, "user": a.user.email if a.user else None, "action": a.action, "entity": a.entity,
        "entity_id": a.entity_id, "details": a.details, "ip_address": a.ip_address, "created_at": a.created_at,
    }
