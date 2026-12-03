from decimal import Decimal
from datetime import date, datetime

from flask import g, has_request_context, request

from ..extensions import db
from ..models import AuditLog


def _clean(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return value


def audit(action: str, entity: str | None = None, entity_id: int | None = None, user_id=None, **details):
    """Add an audit entry to the current session. It is committed with the change it describes."""
    if user_id == "system":  # automatic actions, e.g. a vote closing at its deadline
        user_id = None
    elif user_id is None and has_request_context():
        user = getattr(g, "user", None)
        user_id = user.id if user else None
    ip = None
    if has_request_context():
        ip = (request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip() or None)
    db.session.add(AuditLog(
        user_id=user_id, action=action, entity=entity, entity_id=entity_id,
        details=_clean(details) or None, ip_address=ip,
    ))
