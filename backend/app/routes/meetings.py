"""Meetings: schedule, attendance, minutes and decisions."""
from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models import Meeting, MeetingAttendance, Member
from ..schemas import AttendanceSchema, MeetingCreateSchema, MeetingUpdateSchema
from ..services.notify import notify
from ..utils.audit import audit
from ..utils.auth import FINANCE_ROLES, login_required
from ..utils.errors import ApiError
from flask import g

bp = Blueprint("meetings", __name__, url_prefix="/api/meetings")


def meeting_dict(m: Meeting, detail: bool = False) -> dict:
    present = sum(1 for a in m.attendance if a.status == "present")
    d = {"id": m.id, "title": m.title, "scheduled_at": m.scheduled_at, "location": m.location, "status": m.status,
         "present": present, "has_minutes": bool(m.minutes)}
    if detail:
        by_member = {a.member_id: a.status for a in m.attendance}
        d.update(
            agenda=m.agenda, minutes=m.minutes, decisions=m.decisions,
            attendance=[{"member_id": mem.id, "member": mem.full_name, "status": by_member.get(mem.id)}
                        for mem in Member.query.filter_by(status="active").order_by(Member.full_name)],
            documents=[{"id": doc.id, "title": doc.title, "source": doc.source, "url": doc.url}
                       for doc in m.documents if not doc.archived],
        )
    return d


def _get(mid) -> Meeting:
    m = db.session.get(Meeting, mid)
    if m is None:
        raise ApiError("Meeting not found", 404)
    return m


@bp.get("")
@login_required()
def list_meetings():
    rows = Meeting.query.order_by(Meeting.scheduled_at.desc()).all()
    return jsonify([meeting_dict(m) for m in rows])


@bp.post("")
@login_required(*FINANCE_ROLES)
def create_meeting():
    data = MeetingCreateSchema().load(request.get_json(silent=True) or {})
    m = Meeting(**data, created_by_id=g.user.id)
    db.session.add(m)
    db.session.flush()
    when = m.scheduled_at.strftime("%d %b %Y %H:%M UTC")
    notify("meeting_scheduled", f"Meeting: {m.title}", f"{when}" + (f" at {m.location}" if m.location else ""),
           f"/meetings/{m.id}", email=True)
    audit("meeting_created", "meeting", m.id, title=m.title, scheduled_at=m.scheduled_at)
    db.session.commit()
    return jsonify(meeting_dict(m, detail=True)), 201


@bp.get("/<int:mid>")
@login_required()
def get_meeting(mid):
    return jsonify(meeting_dict(_get(mid), detail=True))


@bp.patch("/<int:mid>")
@login_required(*FINANCE_ROLES)
def update_meeting(mid):
    m = _get(mid)
    data = MeetingUpdateSchema().load(request.get_json(silent=True) or {})
    had_minutes = bool(m.minutes)
    old_status = m.status
    for k, v in data.items():
        setattr(m, k, v)
    if m.status == "cancelled" and old_status != "cancelled":
        notify("meeting_cancelled", f"Cancelled: {m.title}", "", f"/meetings/{m.id}", email=True)
    elif m.minutes and not had_minutes:
        notify("meeting_minutes", f"Minutes posted: {m.title}", "", f"/meetings/{m.id}")
    audit("meeting_updated", "meeting", m.id, fields=sorted(data))
    db.session.commit()
    return jsonify(meeting_dict(m, detail=True))


@bp.put("/<int:mid>/attendance")
@login_required(*FINANCE_ROLES)
def set_attendance(mid):
    m = _get(mid)
    data = AttendanceSchema().load(request.get_json(silent=True) or {})
    existing = {a.member_id: a for a in m.attendance}
    for row in data["attendance"]:
        try:
            member_id, status = int(row["member_id"]), row.get("status")
        except (KeyError, TypeError, ValueError):
            raise ApiError("Each row needs member_id and status", 422)
        if status not in ("present", "absent", "excused", None):
            raise ApiError("Status must be present, absent or excused", 422)
        if status is None:
            if member_id in existing:
                db.session.delete(existing[member_id])
        elif member_id in existing:
            existing[member_id].status = status
        else:
            db.session.add(MeetingAttendance(meeting_id=m.id, member_id=member_id, status=status))
    audit("attendance_recorded", "meeting", m.id)
    db.session.commit()
    db.session.refresh(m)
    return jsonify(meeting_dict(m, detail=True))
