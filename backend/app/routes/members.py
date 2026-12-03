from flask import Blueprint, g, jsonify, request
from werkzeug.security import generate_password_hash

from ..extensions import db
from ..models import Member, PaymentSubmission, User
from ..schemas import MemberCreateSchema, MemberUpdateSchema
from ..serializers import member_dict, payment_dict
from ..services.contributions import generate_dues, member_summary
from ..utils.audit import audit
from ..utils.auth import ADMIN_ROLES, check_role_change, is_finance, login_required
from ..utils.dates import current_month
from ..utils.errors import ApiError

bp = Blueprint("members", __name__, url_prefix="/api/members")


def _get(member_id: int) -> Member:
    m = db.session.get(Member, member_id)
    if m is None:
        raise ApiError("Member not found", 404)
    return m


def _can_see_private(m: Member) -> bool:
    return is_finance(g.user) or g.user.member_id == m.id


@bp.get("")
@login_required()
def list_members():
    """All members with their balance summary. Every member can see everyone's standing (transparency)."""
    through = current_month()
    if generate_dues(through):
        db.session.commit()
    year = request.args.get("year", type=int)
    out = []
    for m in Member.query.order_by(Member.is_founding.desc(), Member.full_name).all():
        s = member_summary(m, through, year)
        s.pop("months")
        out.append({**member_dict(m, _can_see_private(m)), "summary": s})
    return jsonify(out)


@bp.post("")
@login_required(*ADMIN_ROLES)
def create_member():
    data = MemberCreateSchema().load(request.get_json(silent=True) or {})
    m = Member(**{k: data[k] for k in ("full_name", "phone", "email", "address", "joined_on", "is_founding", "notes")})
    db.session.add(m)
    db.session.flush()
    if data["create_login"]:
        if data["role"] != "member":
            check_role_change(g.user, data["role"])
        if User.query.filter(db.func.lower(User.email) == data["email"].lower()).first():
            raise ApiError("An account with this email already exists", 409)
        db.session.add(User(email=data["email"].lower(), role=data["role"], member_id=m.id,
                            password_hash=generate_password_hash(data["initial_password"])))
    audit("member_created", "member", m.id, full_name=m.full_name, login_created=data["create_login"],
          role=data["role"] if data["create_login"] else None)
    db.session.commit()
    return jsonify(member_dict(m)), 201


@bp.get("/<int:member_id>")
@login_required()
def get_member(member_id):
    m = _get(member_id)
    through = current_month()
    if generate_dues(through, [m.id]):
        db.session.commit()
    year = request.args.get("year", type=int)
    payments = (PaymentSubmission.query.filter_by(member_id=m.id)
                .order_by(PaymentSubmission.paid_on.desc(), PaymentSubmission.id.desc()).all())
    return jsonify({
        **member_dict(m, _can_see_private(m)),
        "summary": member_summary(m, through, year),
        "payments": [payment_dict(p) for p in payments],
    })


@bp.patch("/<int:member_id>")
@login_required(*ADMIN_ROLES)
def update_member(member_id):
    m = _get(member_id)
    data = MemberUpdateSchema().load(request.get_json(silent=True) or {})
    before = {k: getattr(m, k) for k in data}
    for k, v in data.items():
        setattr(m, k, v)
    audit("member_updated", "member", m.id, before=before, after=data)
    db.session.commit()
    return jsonify(member_dict(m))
