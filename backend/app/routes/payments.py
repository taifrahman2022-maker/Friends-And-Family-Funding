"""Member payment submissions and treasurer verification.

Only VERIFIED payments reach the ledger and count as collected money.
"""
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import METHOD_TO_ACCOUNT, Member, PaymentAllocation, PaymentSubmission
from ..schemas import PaymentCreateSchema, ReasonSchema, VerifySchema
from ..serializers import payment_dict
from ..services import ledger
from ..services.contributions import generate_dues, reallocate_member
from ..services.finance import money
from ..services.notify import notify
from ..utils.audit import audit
from ..utils.auth import FINANCE_ROLES, RECEIVE_ROLES, can_receive, login_required, require_collection_window
from ..utils.dates import current_month, today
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
    if data["method"] != "cash" and not data.get("reference") and photo is None:
        raise ApiError("Add the bKash/Nagad transaction ID or a screenshot of the payment", 422,
                       {"reference": ["Transaction ID or screenshot needed"]})
    _duplicate_check(data, member_id)

    p = PaymentSubmission(
        member_id=member_id, amount=money(data["amount"]), paid_on=data["paid_on"], method=data["method"],
        reference=data.get("reference"), receipt_url=data.get("receipt_url"), note=data.get("note"),
        submitted_by_id=g.user.id,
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


@bp.post("/<int:payment_id>/reverse")
@login_required(*FINANCE_ROLES)
def reverse_payment(payment_id):
    """Undo a verified payment (e.g. bKash reversal, entered twice). Traceable: the ledger keeps both entries."""
    data = ReasonSchema().load(request.get_json(silent=True) or {})
    p = _get(payment_id)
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
