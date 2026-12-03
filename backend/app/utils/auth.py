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


FINANCE_ROLES = ("treasurer", "super_admin")
ADMIN_ROLES = ("super_admin",)


def is_finance(user: User) -> bool:
    return user.role in FINANCE_ROLES
