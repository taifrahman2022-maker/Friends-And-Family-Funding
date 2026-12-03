"""Group settings visible to every member and editable by Admins."""
from urllib.parse import urlparse

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import Setting
from ..utils.audit import audit
from ..utils.auth import ADMIN_ROLES, login_required
from ..utils.errors import ApiError

bp = Blueprint("settings", __name__, url_prefix="/api/settings")

KEYS = {"drive_folder_url"}


def _all() -> dict:
    values = {s.key: s.value for s in Setting.query.filter(Setting.key.in_(KEYS))}
    return {k: values.get(k) for k in sorted(KEYS)}


@bp.get("")
@login_required()
def get_settings():
    return jsonify(_all())


@bp.put("")
@login_required(*ADMIN_ROLES)
def update_settings():
    body = request.get_json(silent=True) or {}
    unknown = set(body) - KEYS
    if unknown:
        raise ApiError(f"Unknown setting: {', '.join(sorted(unknown))}", 422)
    if "drive_folder_url" in body:
        url = (body["drive_folder_url"] or "").strip() or None
        if url:
            parts = urlparse(url)
            if parts.scheme != "https" or not parts.netloc:
                raise ApiError("Paste the full link, starting with https://", 422, {"drive_folder_url": ["Not a link"]})
            if len(url) > 1000:
                raise ApiError("That link is too long", 422)
        s = db.session.get(Setting, "drive_folder_url") or Setting(key="drive_folder_url")
        old = s.value
        s.value, s.updated_by_id = url, g.user.id
        db.session.add(s)
        audit("setting_changed", "setting", None, key="drive_folder_url", before=old, after=url)
    db.session.commit()
    return jsonify(_all())
