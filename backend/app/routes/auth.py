import hashlib
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models import Invitation, User
from ..schemas import AcceptInviteSchema, ChangePasswordSchema, LoginSchema
from ..serializers import user_dict
from ..utils.audit import audit
from ..utils.auth import issue_token, login_required, set_password
from ..utils.errors import ApiError

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# Same message for unknown email and wrong password, so emails can't be probed.
BAD_LOGIN = "Email or password is incorrect"


def _aware(dt):
    """SQLite drops tzinfo; treat naive datetimes from the DB as UTC."""
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@bp.post("/login")
def login():
    data = LoginSchema().load(request.get_json(silent=True) or {})
    user = User.query.filter(db.func.lower(User.email) == data["email"].lower()).first()
    now = datetime.now(timezone.utc)
    if user is None:
        raise ApiError(BAD_LOGIN, 401)
    if user.locked_until and _aware(user.locked_until) > now:
        raise ApiError("Too many failed attempts. Try again in a few minutes.", 429)
    if not check_password_hash(user.password_hash, data["password"]):
        user.failed_logins += 1
        if user.failed_logins >= current_app.config["MAX_FAILED_LOGINS"]:
            user.locked_until = now + timedelta(minutes=current_app.config["LOCKOUT_MINUTES"])
            user.failed_logins = 0
            audit("login_locked", "user", user.id, user_id=user.id)
        db.session.commit()
        raise ApiError(BAD_LOGIN, 401)
    if not user.is_active:
        raise ApiError("This account has been deactivated", 403)
    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = now
    audit("login", "user", user.id, user_id=user.id)
    db.session.commit()
    return jsonify({"token": issue_token(user), "user": user_dict(user)})


@bp.get("/me")
@login_required()
def me():
    return jsonify(user_dict(g.user))


@bp.post("/change-password")
@login_required()
def change_password():
    data = ChangePasswordSchema().load(request.get_json(silent=True) or {})
    if not check_password_hash(g.user.password_hash, data["current_password"]):
        raise ApiError("Current password is incorrect", 400)
    if data["current_password"] == data["new_password"]:
        raise ApiError("Choose a password different from the current one", 422)
    set_password(g.user, data["new_password"])
    audit("password_changed", "user", g.user.id)
    db.session.commit()
    # a fresh session for this device; every other device is signed out
    return jsonify({"ok": True, "token": issue_token(g.user), "user": user_dict(g.user)})


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@bp.get("/invite/<token>")
def invite_info(token):
    inv = Invitation.query.filter_by(token_hash=hash_token(token)).first()
    if inv is None or inv.used_at or _aware(inv.expires_at) < datetime.now(timezone.utc):
        raise ApiError("This invitation link is invalid or has expired", 404)
    return jsonify({"email": inv.email, "member_name": inv.member.full_name, "role": inv.role})


@bp.post("/accept-invite")
def accept_invite():
    data = AcceptInviteSchema().load(request.get_json(silent=True) or {})
    inv = Invitation.query.filter_by(token_hash=hash_token(data["token"])).first()
    now = datetime.now(timezone.utc)
    if inv is None or inv.used_at or _aware(inv.expires_at) < now:
        raise ApiError("This invitation link is invalid or has expired", 404)
    if inv.member.user is not None:
        raise ApiError("This member already has a login", 409)
    if User.query.filter(db.func.lower(User.email) == inv.email.lower()).first():
        raise ApiError("An account with this email already exists", 409)
    user = User(email=inv.email.lower(), password_hash=generate_password_hash(data["password"]),
                role=inv.role, member_id=inv.member_id)
    db.session.add(user)
    inv.used_at = now
    db.session.flush()
    audit("invite_accepted", "user", user.id, user_id=user.id, invitation_id=inv.id)
    db.session.commit()
    return jsonify({"token": issue_token(user), "user": user_dict(user)}), 201
