from flask import Blueprint, Response, jsonify, request

from ..extensions import db
from ..services import exports
from ..services.contributions import generate_dues
from ..services.reports import annual_report, dashboard, monthly_report
from ..utils.auth import login_required
from ..utils.dates import current_month
from ..utils.errors import ApiError

bp = Blueprint("reports", __name__, url_prefix="/api")


def _fresh_month():
    through = current_month()
    if generate_dues(through):
        db.session.commit()
    return through


@bp.get("/dashboard")
@login_required()
def get_dashboard():
    from flask import g
    from ..models import Member
    from ..services.contributions import member_summary
    from .collection import _window_dict, maybe_send_window_reminder
    through = _fresh_month()
    maybe_send_window_reminder()
    data = dashboard(through)
    data["window"] = _window_dict()
    from ..models import User
    acc = User.query.filter_by(role="accountant", is_active=True).first()
    data["accountant"] = ({"name": acc.member.full_name if acc.member else acc.email,
                           "phone": acc.member.phone if acc.member else None} if acc else None)
    me = db.session.get(Member, g.user.member_id) if g.user.member_id else None
    if me is not None:
        s = member_summary(me, through)
        this = next((x for x in s["months"] if x["period"] == through.strftime("%Y-%m")), None)
        data["me"] = {
            "member_id": me.id, "outstanding": s["outstanding"], "credit": s["credit"],
            "pending_amount": s["pending_amount"], "this_month": this,
        }
    return jsonify(data)


def _report():
    through = _fresh_month()
    kind = request.args.get("kind", "annual")
    year = request.args.get("year", type=int) or through.year
    if kind == "monthly":
        month = request.args.get("month", type=int) or through.month
        if not 1 <= month <= 12:
            raise ApiError("Month must be 1-12")
        return monthly_report(year, month, through), f"faff-{year}-{month:02d}"
    if kind == "annual":
        return annual_report(year, through), f"faff-{year}-annual"
    raise ApiError("kind must be 'monthly' or 'annual'")


@bp.get("/reports")
@login_required()
def get_report():
    report, _ = _report()
    return jsonify(report)


@bp.get("/reports/export")
@login_required()
def export_report():
    report, name = _report()
    fmt = request.args.get("format", "pdf")
    if fmt == "pdf":
        body, mime = exports.to_pdf(report), "application/pdf"
    elif fmt == "xlsx":
        body, mime = exports.to_xlsx(report), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raise ApiError("format must be pdf or xlsx")
    return Response(body, mimetype=mime, headers={"Content-Disposition": f'attachment; filename="{name}.{fmt}"'})
