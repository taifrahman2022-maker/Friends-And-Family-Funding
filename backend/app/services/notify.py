"""In-app notifications, with optional email when SMTP is configured.

Email is off unless SMTP_HOST is set. A failed email never blocks the action that triggered it.
"""
import os
import smtplib
from email.message import EmailMessage

from flask import current_app

from ..extensions import db
from ..models import Notification, User


def _recipients(member_ids=None, roles=None) -> list[User]:
    q = User.query.filter(User.is_active.is_(True))
    if member_ids is not None:
        if not member_ids:
            return []
        q = q.filter(User.member_id.in_(list(member_ids)))
    if roles:
        q = q.filter(User.role.in_(roles))
    return q.all()


def notify(kind: str, title: str, body: str = "", link: str | None = None, *, member_ids=None, roles=None,
           exclude_user_id: int | None = None, email: bool = False) -> int:
    """Create a notification for each matching active user. member_ids=None and roles=None means everyone."""
    users = [u for u in _recipients(member_ids, roles) if u.id != exclude_user_id]
    for u in users:
        db.session.add(Notification(user_id=u.id, kind=kind, title=title[:200], body=body, link=link))
    if email and users:
        send_email([u.email for u in users], title, body, link)
    return len(users)


def send_email(to: list[str], subject: str, body: str, link: str | None = None) -> bool:
    host = os.environ.get("SMTP_HOST")
    if not host or not to:
        return False
    msg = EmailMessage()
    msg["Subject"] = f"[FAFF] {subject}"
    msg["From"] = os.environ.get("SMTP_FROM", os.environ.get("SMTP_USER", "faff@localhost"))
    msg["To"] = msg["From"]
    msg["Bcc"] = ", ".join(to)  # members don't see each other's addresses
    url = f"{current_app.config['FRONTEND_URL']}{link}" if link else current_app.config["FRONTEND_URL"]
    msg.set_content(f"{body}\n\nOpen: {url}\n\n— Friends And Family Funding")
    try:
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=10) as s:
            s.starttls()
            if os.environ.get("SMTP_USER"):
                s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            s.send_message(msg)
        return True
    except Exception:  # noqa: BLE001
        current_app.logger.exception("Email sending failed")
        return False
