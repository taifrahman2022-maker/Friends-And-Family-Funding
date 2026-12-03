"""Super Admin and treasurer tools: invitations, users, contribution rules, dues, audit log."""
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import generate_password_hash

from ..extensions import db
from ..models import AuditLog, ContributionDue, ContributionRule, Invitation, Member, User
from ..schemas import GenerateDuesSchema, InviteSchema, RuleSchema, UserUpdateSchema
from ..serializers import audit_dict, user_dict
from ..services.contributions import generate_dues
from ..utils.audit import audit
from ..utils.auth import ADMIN_ROLES, FINANCE_ROLES, login_required
from ..utils.dates import parse_month
from ..utils.errors import ApiError
from .auth import hash_token

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@bp.post("/invitations")
@login_required(*ADMIN_ROLES)
def create_invitation():
    """Account creation, method 2: send the member a one-time registration link."""
    data = InviteSchema().load(request.get_json(silent=True) or {})
    member = db.session.get(Member, data["member_id"])
    if member is None:
        raise ApiError("Member not found", 404)
    if member.user is not None:
        raise ApiError("This member already has a login", 409)
    token = secrets.token_urlsafe(32)
    inv = Invitation(member_id=member.id, email=data["email"].lower(), role=data["role"],
                     token_hash=hash_token(token), created_by_id=g.user.id,
                     expires_at=datetime.now(timezone.utc) + timedelta(days=current_app.config["INVITE_DAYS"]))
    db.session.add(inv)
    db.session.flush()
    audit("invitation_created", "invitation", inv.id, member_id=member.id, email=inv.email, role=inv.role)
    db.session.commit()
    # The raw token is shown once here and never stored.
    return jsonify({"link": f"{current_app.config['FRONTEND_URL']}/accept-invite?token={token}",
                    "expires_at": inv.expires_at}), 201


@bp.get("/users")
@login_required(*ADMIN_ROLES)
def list_users():
    return jsonify([user_dict(u) for u in User.query.order_by(User.email).all()])


@bp.patch("/users/<int:user_id>")
@login_required(*ADMIN_ROLES)
def update_user(user_id):
    data = UserUpdateSchema().load(request.get_json(silent=True) or {})
    user = db.session.get(User, user_id)
    if user is None:
        raise ApiError("User not found", 404)
    if user.id == g.user.id and (data.get("role", "super_admin") != "super_admin" or data.get("is_active") is False):
        raise ApiError("You cannot remove your own Super Admin access", 409)
    changes = {}
    if "role" in data:
        changes["role"] = [user.role, data["role"]]
        user.role = data["role"]
    if "is_active" in data:
        changes["is_active"] = [user.is_active, data["is_active"]]
        user.is_active = data["is_active"]
    if "reset_password" in data:
        user.password_hash = generate_password_hash(data["reset_password"])
        user.failed_logins, user.locked_until = 0, None
        changes["password"] = "reset"
    audit("user_updated", "user", user.id, **changes)
    db.session.commit()
    return jsonify(user_dict(user))


@bp.get("/rules")
@login_required()
def list_rules():
    return jsonify([
        {"id": r.id, "effective_from": r.effective_from, "normal_amount": r.normal_amount,
         "booster_amount": r.booster_amount, "booster_months": r.booster_months, "notes": r.notes}
        for r in ContributionRule.query.order_by(ContributionRule.effective_from).all()
    ])


@bp.post("/rules")
@login_required(*ADMIN_ROLES)
def create_rule():
    """A new rule applies from its month onward. Dues already generated are never changed."""
    data = RuleSchema().load(request.get_json(silent=True) or {})
    if ContributionRule.query.filter_by(effective_from=data["effective_from"]).first():
        raise ApiError("A rule already starts that month", 409)
    if ContributionDue.query.filter(ContributionDue.period >= data["effective_from"]).first():
        raise ApiError("Dues already exist for that month or later. Choose a later start month.", 409)
    r = ContributionRule(effective_from=data["effective_from"], normal_amount=Decimal(data["normal_amount"]),
                         booster_amount=Decimal(data["booster_amount"]),
                         booster_months=",".join(str(m) for m in sorted(set(data["booster_months"]))),
                         notes=data.get("notes"))
    db.session.add(r)
    db.session.flush()
    audit("rule_created", "contribution_rule", r.id, **data)
    db.session.commit()
    return jsonify({"id": r.id}), 201


@bp.post("/dues/generate")
@login_required(*FINANCE_ROLES)
def generate():
    """Create dues ahead of time (e.g. the rest of the year) so members can see what is coming."""
    data = GenerateDuesSchema().load(request.get_json(silent=True) or {})
    created = generate_dues(parse_month(data["through"]))
    audit("dues_generated", None, None, through=data["through"], created=created)
    db.session.commit()
    return jsonify({"created": created})


@bp.get("/audit-logs")
@login_required(*ADMIN_ROLES)
def audit_logs():
    limit = min(request.args.get("limit", 200, type=int), 1000)
    rows = AuditLog.query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return jsonify([audit_dict(a) for a in rows])


@bp.post("/reminders")
@login_required(*FINANCE_ROLES)
def send_reminders():
    """Payment reminders: 'dues' goes to members with outstanding dues; 'booster' goes to everyone."""
    from ..schemas import ReminderSchema
    from ..services.contributions import member_summary
    from ..services.notify import notify
    from ..utils.dates import current_month
    data = ReminderSchema().load(request.get_json(silent=True) or {})
    through = current_month()
    generate_dues(through)
    sent = 0
    if data["kind"] == "dues":
        for m in Member.query.filter_by(status="active").all():
            s = member_summary(m, through)
            if s["outstanding"] > 0:
                sent += notify("dues_reminder", f"Reminder: ৳{s['outstanding']:,.2f} outstanding",
                               "Please pay and submit the transaction ID on the Payments page.",
                               f"/members/{m.id}", member_ids=[m.id], email=data["email"])
    else:
        rule = ContributionRule.query.order_by(ContributionRule.effective_from.desc()).first()
        amount = rule.booster_amount if rule else Decimal("2000")
        sent = notify("booster_reminder", f"Booster month: ৳{amount:,.2f} due",
                      "May and November contributions are the booster amount instead of the normal one.",
                      "/payments", email=data["email"])
    audit("reminders_sent", None, None, kind=data["kind"], recipients=sent)
    db.session.commit()
    return jsonify({"sent": sent})
