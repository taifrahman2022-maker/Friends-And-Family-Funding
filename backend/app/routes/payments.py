"""Member payment submissions and treasurer verification.

Only VERIFIED payments reach the ledger and count as collected money.
"""
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import METHOD_TO_ACCOUNT, Member, PaymentAllocation, PaymentSubmission
from ..schemas import PaymentCreateSchema, PaymentEditSchema, ReasonSchema, VerifySchema
from ..serializers import payment_dict
from ..services import ledger
from ..services.contributions import generate_dues, reallocate_member
from ..services.finance import money
from ..services.notify import notify
from ..utils.audit import audit
from ..utils.auth import FINANCE_ROLES, RECEIVE_ROLES, can_receive, login_required, require_collection_window
from ..utils.dates import current_month, parse_month, today
from ..utils.errors import ApiError

bp = Blueprint("payments", __name__, url_prefix="/api/payments")


def _get(payment_id: int) -> PaymentSubmission:
    p = db.session.get(PaymentSubmission, payment_id)
    if p is None:
        raise ApiError("Payment not found", 404)
    return p


@bp.get("")
@login_required()
def list_payments():
    q = PaymentSubmission.query
    status = request.args.get("status")
    member_id = request.args.get("member_id", type=int)
    if status:
        q = q.filter_by(status=status)
    if member_id:
        q = q.filter_by(member_id=member_id)
    if not can_receive(g.user):
        # Members see their own submissions in full; others' verified payments are visible on member pages.
        q = q.filter_by(member_id=g.user.member_id)
    rows = q.order_by(PaymentSubmission.created_at.desc()).limit(500).all()
    return jsonify([payment_dict(p) for p in rows])


def _duplicate_check(data, member_id):
    active = PaymentSubmission.status.in_(["pending", "verified"])
    if data.get("reference"):
        clash = PaymentSubmission.query.filter(
            active, PaymentSubmission.method == data["method"],
            db.func.lower(PaymentSubmission.reference) == data["reference"].strip().lower(),
        ).first()
        if clash:
            raise ApiError(f"This {data['method']} reference was already submitted (payment #{clash.id})", 409)
    if not data["confirm_duplicate"]:
        similar = PaymentSubmission.query.filter(
            active, PaymentSubmission.member_id == member_id, PaymentSubmission.amount == data["amount"],
            PaymentSubmission.paid_on == data["paid_on"], PaymentSubmission.method == data["method"],
        ).first()
        if similar:
            raise ApiError("A payment with the same amount, date and method already exists. "
                           "Submit again with 'confirm duplicate' if this really is a second payment.",
                           409, {"possible_duplicate_of": similar.id})


def _verify(p: PaymentSubmission, account: str | None):
    if p.status != "pending":
        raise ApiError(f"Only pending payments can be verified (this one is {p.status})", 409)
    if g.user.member_id == p.member_id:
        raise ApiError("You cannot verify your own payment. Ask the other treasurer or the Super Admin.", 403)
    txn = ledger.post(
        txn_type="contribution", direction="in", amount=p.amount, txn_date=p.paid_on,
        account=account or METHOD_TO_ACCOUNT[p.method], member_id=p.member_id, user=g.user,
        description=f"Contribution from {p.member.full_name} via {p.method}"
                    + (f" (ref {p.reference})" if p.reference else ""),
    )
    p.status = "verified"
    p.verified_by_id = g.user.id
    p.verified_at = datetime.now(timezone.utc)
    p.transaction_id = txn.id
    db.session.flush()
    generate_dues(current_month(), [p.member_id])
    reallocate_member(p.member_id)
    audit("payment_verified", "payment", p.id, amount=p.amount, transaction=txn.reference)
    notify("payment_verified", f"Payment received: ৳{p.amount:,.2f}",
           f"Your {p.method} payment of {p.paid_on:%d %b %Y} has been recorded.",
           f"/members/{p.member_id}", member_ids=[p.member_id], exclude_user_id=g.user.id)


RECORD_METHODS = ("cash", "bkash", "nagad")


@bp.post("")
@login_required()
def submit_payment():
    """The accountant records money received (bKash, Nagad or hand cash), optionally with a photo or
    screenshot. It counts as verified straight away. A payment for the recorder's own account waits
    for someone else to verify it. Admins can record at any time; the accountant only in the window."""
    if not can_receive(g.user):
        raise ApiError("Payments are recorded by the accountant. Pay by bKash, Nagad or hand cash and "
                       "they will record it.", 403)
    is_form = bool(request.content_type and request.content_type.startswith("multipart/form-data"))
    raw = {k: v for k, v in request.form.items() if v != ""} if is_form else (request.get_json(silent=True) or {})
    data = PaymentCreateSchema().load(raw)
    require_collection_window(g.user)
    if data["method"] not in RECORD_METHODS:
        raise ApiError("Use bKash, Nagad or hand cash", 422, {"method": ["bKash, Nagad or cash"]})
    if data.get("reference"):
        data["reference"] = data["reference"].strip()
    member_id = data["member_id"] or g.user.member_id
    member = db.session.get(Member, member_id) if member_id else None
    if member is None:
        raise ApiError("Choose which member this payment is for", 422, {"member_id": ["Required"]})
    if data["paid_on"] > today():
        raise ApiError("Payment date cannot be in the future", 422, {"paid_on": ["Future date"]})
    photo = request.files.get("receipt") if is_form else None
    for_period = parse_month(data["for_period"]) if data.get("for_period") else None
    _duplicate_check(data, member_id)

    p = PaymentSubmission(
        member_id=member_id, amount=money(data["amount"]), paid_on=data["paid_on"], method=data["method"],
        reference=data.get("reference"), receipt_url=data.get("receipt_url"), note=data.get("note"),
        submitted_by_id=g.user.id, for_period=for_period,
    )
    db.session.add(p)
    db.session.flush()
    if photo is not None:
        from .documents import IMAGE_EXTS, read_upload, store_upload
        blob, ext, digest = read_upload(photo, IMAGE_EXTS)
        doc = store_upload(blob, ext, digest, filename=photo.filename, category="payment_receipts",
                           title=f"Receipt: {member.full_name} ৳{p.amount:,.0f} {p.paid_on:%d %b %Y}",
                           visibility="finance", user_id=g.user.id, member_id=member_id, document_date=p.paid_on)
        p.receipt_document_id = doc.id
    audit("payment_recorded", "payment", p.id, member_id=member_id, amount=p.amount, method=p.method,
          receipt=bool(photo))
    if data["verify_now"] and member_id != g.user.member_id:
        _verify(p, data.get("account"))
    else:
        notify("payment_submitted", f"Payment to verify: {member.full_name}",
               f"৳{p.amount:,.2f} via {p.method}", "/payments?status=pending",
               roles=list(RECEIVE_ROLES), exclude_user_id=g.user.id)
    db.session.commit()
    return jsonify(payment_dict(p)), 201


@bp.post("/<int:payment_id>/verify")
@login_required(*RECEIVE_ROLES)
def verify_payment(payment_id):
    require_collection_window(g.user)
    data = VerifySchema().load(request.get_json(silent=True) or {})
    p = _get(payment_id)
    _verify(p, data.get("account"))
    db.session.commit()
    return jsonify(payment_dict(p))


@bp.post("/<int:payment_id>/reject")
@login_required(*RECEIVE_ROLES)
def reject_payment(payment_id):
    require_collection_window(g.user)
    data = ReasonSchema().load(request.get_json(silent=True) or {})
    p = _get(payment_id)
    if p.status != "pending":
        raise ApiError(f"Only pending payments can be rejected (this one is {p.status})", 409)
    p.status = "rejected"
    p.rejection_reason = data["reason"]
    p.verified_by_id = g.user.id
    p.verified_at = datetime.now(timezone.utc)
    audit("payment_rejected", "payment", p.id, reason=data["reason"])
    notify("payment_rejected", f"Payment not accepted: ৳{p.amount:,.2f}", data["reason"],
           "/payments?status=rejected", member_ids=[p.member_id])
    db.session.commit()
    return jsonify(payment_dict(p))


def _check_can_change(p: PaymentSubmission):
    require_collection_window(g.user)
    if p.member_id == g.user.member_id and g.user.role not in ("super_admin", "admin"):
        raise ApiError("You can't change your own payment. Ask an Admin.", 403)


@bp.post("/<int:payment_id>/reverse")
@login_required(*RECEIVE_ROLES)
def reverse_payment(payment_id):
    """Undo (delete) a verified payment, e.g. entered twice. Traceable: the ledger keeps both entries."""
    data = ReasonSchema().load(request.get_json(silent=True) or {})
    p = _get(payment_id)
    _check_can_change(p)
    if p.status != "verified":
        raise ApiError("Only verified payments can be reversed", 409)
    from ..models import Transaction
    txn = db.session.get(Transaction, p.transaction_id)
    reversal = ledger.reverse(txn, g.user, data["reason"], today())
    removed = [(a.due.period.strftime("%Y-%m"), str(a.amount)) for a in p.allocations]
    PaymentAllocation.query.filter_by(submission_id=p.id).delete()
    p.status = "reversed"
    p.rejection_reason = data["reason"]
    db.session.flush()
    db.session.expire(p, ["allocations"])
    reallocate_member(p.member_id)
    audit("payment_reversed", "payment", p.id, reason=data["reason"],
          reversal=reversal[0].reference, removed_allocations=removed)
    db.session.commit()
    return jsonify(payment_dict(p))


@bp.patch("/<int:payment_id>")
@login_required(*RECEIVE_ROLES)
def edit_payment(payment_id):
    """Correct a recorded payment from any month: member, amount, date, method, transaction ID or photo.

    Nothing is erased. For a verified payment the old ledger entry is reversed and the corrected amount
    is posted again, and both members' months are recalculated. Before/after values go to the audit log.
    """
    p = _get(payment_id)
    _check_can_change(p)
    if p.status not in ("verified", "pending"):
        raise ApiError(f"A {p.status} payment can't be edited", 409)
    is_form = bool(request.content_type and request.content_type.startswith("multipart/form-data"))
    raw = {k: v for k, v in request.form.items()} if is_form else (request.get_json(silent=True) or {})
    data = PaymentEditSchema().load(raw)
    photo = request.files.get("receipt") if is_form else None
    before = {"member_id": p.member_id, "amount": p.amount, "paid_on": p.paid_on, "method": p.method,
              "reference": p.reference, "note": p.note, "for_period": p.for_period}

    new = {k: data[k] for k in ("member_id", "amount", "paid_on", "method", "reference", "note", "for_period") if k in data}
    if "for_period" in new:
        new["for_period"] = parse_month(new["for_period"]) if new["for_period"] else None
    if "reference" in new:
        new["reference"] = (new["reference"] or "").strip() or None
    if "amount" in new:
        new["amount"] = money(new["amount"])
    after = {**before, **new}
    member = db.session.get(Member, after["member_id"])
    if member is None:
        raise ApiError("Choose which member this payment is for", 422)
    if after["member_id"] == g.user.member_id and g.user.role not in ("super_admin", "admin"):
        raise ApiError("You can't move a payment to your own account. Ask an Admin.", 403)
    if after["paid_on"] > today():
        raise ApiError("Payment date cannot be in the future", 422)
    if after["reference"]:
        clash = PaymentSubmission.query.filter(
            PaymentSubmission.id != p.id, PaymentSubmission.status.in_(["pending", "verified"]),
            PaymentSubmission.method == after["method"],
            db.func.lower(PaymentSubmission.reference) == after["reference"].lower()).first()
        if clash:
            raise ApiError(f"This {after['method']} transaction ID is already used by payment #{clash.id}", 409)

    changed = {k: [before[k], after[k]] for k in before if before[k] != after[k]}
    if not changed and photo is None:
        return jsonify(payment_dict(p))

    money_changed = any(k in changed for k in ("member_id", "amount", "paid_on", "method"))
    if p.status == "verified" and money_changed:
        from ..models import Transaction
        old_txn = db.session.get(Transaction, p.transaction_id)
        ledger.reverse(old_txn, g.user, f"Payment #{p.id} corrected", today())
        PaymentAllocation.query.filter_by(submission_id=p.id).delete()
        for k, v in new.items():
            setattr(p, k, v)
        txn = ledger.post(txn_type="contribution", direction="in", amount=p.amount, txn_date=p.paid_on,
                          account=METHOD_TO_ACCOUNT[p.method], member_id=p.member_id, user=g.user,
                          description=f"Contribution from {member.full_name} via {p.method} (corrected #{p.id})"
                                      + (f" (ref {p.reference})" if p.reference else ""))
        p.transaction_id = txn.id
    else:
        for k, v in new.items():
            setattr(p, k, v)
        if p.status == "verified" and "for_period" in changed:  # same money, different month: re-spread it
            PaymentAllocation.query.filter_by(submission_id=p.id).delete()
    if photo is not None:
        from .documents import IMAGE_EXTS, read_upload, store_upload
        blob, ext, digest = read_upload(photo, IMAGE_EXTS)
        doc = store_upload(blob, ext, digest, filename=photo.filename, category="payment_receipts",
                           title=f"Receipt: {member.full_name} ৳{p.amount:,.0f} {p.paid_on:%d %b %Y}",
                           visibility="finance", user_id=g.user.id, member_id=p.member_id, document_date=p.paid_on)
        p.receipt_document_id = doc.id
        changed["photo"] = "replaced"
    p.edited_at = datetime.now(timezone.utc)
    p.edited_by_id = g.user.id
    db.session.flush()
    db.session.expire(p, ["allocations"])
    if p.status == "verified":
        generate_dues(current_month(), list({before["member_id"], p.member_id}))
        for mid in {before["member_id"], p.member_id}:
            reallocate_member(mid)
    audit("payment_edited", "payment", p.id, changes=changed, reason=data.get("reason"))
    if money_changed and p.status == "verified":
        notify("payment_edited", f"Payment corrected: ৳{p.amount:,.2f}",
               f"Your payment record of {p.paid_on:%d %b %Y} was corrected by the accountant.",
               f"/payments?month={p.paid_on:%Y-%m}", member_ids=list({before["member_id"], p.member_id}))
    db.session.commit()
    return jsonify(payment_dict(p))


@bp.get("/months")
@login_required()
def months_summary():
    """Every month from the start of contributions to now: money received (by date paid) and money expected."""
    from ..models import ContributionDue, ContributionRule
    from ..services.finance import iter_months
    first = ContributionRule.query.order_by(ContributionRule.effective_from).first()
    this_month = current_month()
    start = first.effective_from if first else this_month
    generate_dues(this_month)
    received = {}
    for paid_on, amount in (db.session.query(PaymentSubmission.paid_on, PaymentSubmission.amount)
                            .filter(PaymentSubmission.status == "verified")):
        key = paid_on.strftime("%Y-%m")
        received[key] = received.get(key, money(0)) + money(amount)
    counts = {}
    for (paid_on,) in db.session.query(PaymentSubmission.paid_on).filter(PaymentSubmission.status == "verified"):
        key = paid_on.strftime("%Y-%m")
        counts[key] = counts.get(key, 0) + 1
    expected = {}
    for period, amount in db.session.query(ContributionDue.period, ContributionDue.amount_due).filter(
            ContributionDue.period <= this_month):
        key = period.strftime("%Y-%m")
        expected[key] = expected.get(key, money(0)) + money(amount)
    out = []
    for m in iter_months(start, this_month):
        key = m.strftime("%Y-%m")
        out.append({"month": key, "received": received.get(key, money(0)), "expected": expected.get(key, money(0)),
                    "payments": counts.get(key, 0)})
    db.session.commit()
    return jsonify(out)


@bp.get("/member-month")
@login_required()
def member_month():
    """One member, one month: what was due, what has been paid towards it, and the payments involved."""
    from ..models import ContributionDue
    try:
        month = parse_month(request.args["month"])
        member = db.session.get(Member, int(request.args["member_id"]))
    except (KeyError, ValueError, IndexError, TypeError):
        raise ApiError("Give member_id and month=YYYY-MM")
    if member is None:
        raise ApiError("Member not found", 404)
    this_month = current_month()
    generate_dues(max(month, this_month), [member.id])
    db.session.commit()
    due = ContributionDue.query.filter_by(member_id=member.id, period=month).first()
    covering = []
    paid = money(0)
    if due is not None:
        for a in PaymentAllocation.query.filter_by(due_id=due.id).all():
            paid += money(a.amount)
            covering.append(a.submission_id)
    from ..services.finance import due_status
    status = "not due" if due is None else due_status(due.amount_due, paid)
    if due is not None and month > this_month and status == "unpaid":
        status = "upcoming"
    payments = (PaymentSubmission.query
                .filter(PaymentSubmission.member_id == member.id,
                        db.or_(PaymentSubmission.id.in_(covering or [0]), PaymentSubmission.for_period == month),
                        PaymentSubmission.status.in_(["verified", "pending"]))
                .order_by(PaymentSubmission.paid_on, PaymentSubmission.id).all())
    out = []
    for p in payments:
        d = payment_dict(p)
        if not (can_receive(g.user) or p.member_id == g.user.member_id):
            d["receipt_document_id"] = None
        d["for_this_month"] = money(sum((money(a.amount) for a in p.allocations if due and a.due_id == due.id), money(0)))
        out.append(d)
    return jsonify({
        "member_id": member.id, "member": member.full_name, "month": month.strftime("%Y-%m"),
        "due": money(due.amount_due) if due else money(0), "kind": due.kind if due else None,
        "paid": paid, "remaining": money((due.amount_due if due else 0)) - paid, "status": status,
        "payments": out,
    })


@bp.get("/history")
@login_required()
def month_history():
    """All payments received in one month, for every member to see. Photos only for those allowed."""
    from ..utils.dates import parse_month
    from ..services.finance import add_months
    try:
        month = parse_month(request.args.get("month") or current_month().strftime("%Y-%m"))
    except (ValueError, IndexError):
        raise ApiError("Use month=YYYY-MM")
    statuses = ["verified", "pending"] if can_receive(g.user) else ["verified"]
    rows = (PaymentSubmission.query
            .filter(PaymentSubmission.paid_on >= month, PaymentSubmission.paid_on < add_months(month, 1),
                    PaymentSubmission.status.in_(statuses))
            .order_by(PaymentSubmission.paid_on, PaymentSubmission.id).all())
    out = []
    for p in rows:
        d = payment_dict(p)
        mine = p.member_id == g.user.member_id
        if not (can_receive(g.user) or mine):
            d["receipt_document_id"] = None  # proof photos stay private to the member and the finance team
            d["note"] = None
        d["has_receipt"] = bool(p.receipt_document_id)
        out.append(d)
    total = money(sum((money(p.amount) for p in rows if p.status == "verified"), money(0)))
    return jsonify({"month": month.strftime("%Y-%m"), "total": total, "count": len(out), "payments": out})


@bp.get("/import/template")
@login_required(*FINANCE_ROLES)
def import_template():
    from flask import Response
    from ..services.importer import TEMPLATE
    return Response(TEMPLATE, mimetype="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="faff-payments-template.csv"'})


@bp.post("/import")
@login_required(*FINANCE_ROLES)
def import_payments():
    """Bring in past payments from a CSV, as verified. Send dry_run=true first to preview.

    Nothing is saved if any row has an error. Rows that already exist (same reference, or same
    member/amount/date/method) are skipped, so the same file can be imported twice safely.
    """
    from ..services.importer import parse_csv
    if request.files.get("file"):
        raw = request.files["file"].read(2 * 1024 * 1024 + 1)
        dry_run = request.form.get("dry_run", "true").lower() != "false"
    else:
        body = request.get_json(silent=True) or {}
        raw = (body.get("csv") or "").encode()
        dry_run = bool(body.get("dry_run", True))
    if len(raw) > 2 * 1024 * 1024:
        raise ApiError("The CSV is larger than 2 MB. Split it into smaller files.", 413)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    members = [{"id": m.id, "full_name": m.full_name, "email": m.email} for m in Member.query.all()]
    try:
        rows = parse_csv(text, members, today())
    except ValueError as e:
        raise ApiError(str(e), 422)

    for r in rows:  # mark rows already in the system
        if r["errors"]:
            r["status"] = "error"
            continue
        q = PaymentSubmission.query.filter(PaymentSubmission.status.in_(["pending", "verified"]))
        if r["reference"]:
            exists = q.filter(PaymentSubmission.method == r["method"],
                              db.func.lower(PaymentSubmission.reference) == r["reference"].lower()).first()
        else:
            exists = q.filter(PaymentSubmission.member_id == r["member_id"], PaymentSubmission.amount == r["amount"],
                              PaymentSubmission.paid_on == r["paid_on"], PaymentSubmission.method == r["method"]).first()
        r["status"] = "exists" if exists else "new"

    summary = {
        "rows": len(rows),
        "new": sum(r["status"] == "new" for r in rows),
        "exists": sum(r["status"] == "exists" for r in rows),
        "errors": sum(r["status"] == "error" for r in rows),
        "new_total": money(sum((r["amount"] for r in rows if r["status"] == "new"), money(0))),
    }
    if dry_run or summary["errors"]:
        return jsonify({"saved": False, "summary": summary, "rows": rows})

    touched = set()
    for r in rows:
        if r["status"] != "new":
            continue
        p = PaymentSubmission(member_id=r["member_id"], amount=r["amount"], paid_on=r["paid_on"], method=r["method"],
                              reference=r["reference"], note=(r["note"] or "") + " [imported]", submitted_by_id=g.user.id,
                              status="verified", verified_by_id=g.user.id, verified_at=datetime.now(timezone.utc))
        db.session.add(p)
        db.session.flush()
        member = db.session.get(Member, r["member_id"])
        txn = ledger.post(txn_type="contribution", direction="in", amount=p.amount, txn_date=p.paid_on,
                          account=METHOD_TO_ACCOUNT[p.method], member_id=p.member_id, user=g.user,
                          description=f"Contribution from {member.full_name} via {p.method} (imported)"
                                      + (f" (ref {p.reference})" if p.reference else ""))
        p.transaction_id = txn.id
        touched.add(p.member_id)
    db.session.flush()
    generate_dues(current_month(), list(touched))
    for mid in touched:
        reallocate_member(mid)
    audit("payments_imported", "payment", None, **{k: v for k, v in summary.items()})
    db.session.commit()
    return jsonify({"saved": True, "summary": summary, "rows": rows}), 201
