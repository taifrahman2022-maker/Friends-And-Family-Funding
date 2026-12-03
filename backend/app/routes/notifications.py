from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import Notification, utcnow
from ..utils.auth import login_required

bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@bp.get("")
@login_required()
def list_notifications():
    q = Notification.query.filter_by(user_id=g.user.id)
    unread = Notification.query.filter_by(user_id=g.user.id, read_at=None).count()
    if request.args.get("unread") == "1":
        q = q.filter(Notification.read_at.is_(None))
    rows = q.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(50).all()
    return jsonify({
        "unread": unread,
        "items": [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "link": n.link,
                   "read": n.read_at is not None, "created_at": n.created_at} for n in rows],
    })


@bp.post("/read")
@login_required()
def mark_read():
    body = request.get_json(silent=True) or {}
    q = Notification.query.filter_by(user_id=g.user.id, read_at=None)
    if not body.get("all"):
        ids = [int(i) for i in body.get("ids", []) if str(i).isdigit()]
        q = q.filter(Notification.id.in_(ids or [0]))
    count = 0
    for n in q.all():
        n.read_at = utcnow()
        count += 1
    db.session.commit()
    return jsonify({"marked": count})
