"""Login tokens and role checks."""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, g, request

from ..extensions import db
from ..models import User
from .errors import ApiError


def issue_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(hours=current_app.config["JWT_HOURS"]),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def set_password(user: User, raw: str) -> None:
    """Change a password and sign the account out everywhere else (older login sessions stop working)."""
    from werkzeug.security import generate_password_hash
    user.password_hash = generate_password_hash(raw)
    user.password_changed_at = datetime.now(timezone.utc)
    user.failed_logins, user.locked_until = 0, None


def _current_user() -> User:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise ApiError("Please log in", 401)
    try:
        payload = jwt.decode(header[7:], current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError("Your session has expired, please log in again", 401)
    except jwt.InvalidTokenError:
        raise ApiError("Invalid login session", 401)
    # Always reload from the database so a deactivated user or changed role takes effect immediately.
    user = db.session.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise ApiError("Account is not active", 401)
    changed = user.password_changed_at
    if changed is not None:
        if changed.tzinfo is None:  # SQLite drops the time zone
            changed = changed.replace(tzinfo=timezone.utc)
        if int(payload.get("iat", 0)) < int(changed.timestamp()):
            raise ApiError("Your password was changed. Please log in again.", 401)
    return user


def login_required(*roles: str):
    """Use as @login_required() for any logged-in user or @login_required("treasurer", "super_admin")."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            g.user = _current_user()
            if roles and g.user.role not in roles:
                raise ApiError("You do not have permission to do this", 403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# Role ladder, highest first:
#   super_admin  owner; the only one who can appoint or remove Admins
#   admin        controls everything else (appointed by the Super Admin)
#   treasurer    verifies payments, records expenses, investments, meetings
#   accountant   records money received, only in the monthly collection window (one per group)
#   member       submits own payments, votes, views everything shared
FINANCE_ROLES = ("treasurer", "admin", "super_admin")
ADMIN_ROLES = ("super_admin", "admin")
RECEIVE_ROLES = FINANCE_ROLES + ("accountant",)
TOP_ROLES = ("super_admin", "admin")  # only the Super Admin can grant or change these


def is_finance(user: User) -> bool:
    return user.role in FINANCE_ROLES


def can_receive(user: User) -> bool:
    return user.role in RECEIVE_ROLES


def require_collection_window(user: User):
    """The accountant may record or verify money received only inside the monthly window."""
    if user.role != "accountant":
        return
    from .dates import collection_window
    w = collection_window()
    if not w["open"]:
        raise ApiError(f"The accountant can record payments only from the {w['start_day']}th to the "
                       f"{w['end_day']}th of the month. Next window opens {w['next_open']:%d %b %Y}.", 403)


def check_role_change(actor: User, new_role: str, target: User | None = None):
    """Who may give which role. Raises ApiError when not allowed."""
    if actor.role not in ADMIN_ROLES:
        raise ApiError("Only an Admin can change roles", 403)
    if actor.role != "super_admin" and (new_role in TOP_ROLES or (target is not None and target.role in TOP_ROLES)):
        raise ApiError("Only the Super Admin can appoint, change or remove Admins", 403)
    if new_role == "accountant":
        q = User.query.filter(User.role == "accountant", User.is_active.is_(True))
        if target is not None:
            q = q.filter(User.id != target.id)
        other = q.first()
        if other:
            name = other.member.full_name if other.member else other.email
            raise ApiError(f"{name} is already the accountant. Change their role first.", 409)
