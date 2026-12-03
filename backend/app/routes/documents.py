"""Document Center: uploaded files (kept in the database) and Google Drive / web links.

Files are never publicly reachable: every download checks the login and the document's visibility.
"""
import hashlib
import os

from datetime import datetime, timedelta, timezone

import jwt
from flask import Blueprint, Response, current_app, g, jsonify, request
from marshmallow import ValidationError

from ..extensions import db
from ..models import Document, DocumentFile, DocumentFolder, Investment, Meeting, Member, PaymentSubmission
from ..schemas import DocumentSchema, ReasonSchema
from ..services.thumbs import IMAGE_TYPES, make_thumb
from ..utils.audit import audit
from ..utils.auth import ADMIN_ROLES, FINANCE_ROLES, is_finance, login_required
from ..utils.errors import ApiError

bp = Blueprint("documents", __name__, url_prefix="/api/documents")

ALLOWED = {
    ".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".heic": "image/heic", ".gif": "image/gif", ".txt": "text/plain", ".csv": "text/csv",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".doc": "application/msword", ".xls": "application/vnd.ms-excel",
}
# Quick content checks so a renamed executable can't pass as a PDF or image
MAGIC = {".pdf": [b"%PDF"], ".png": [b"\x89PNG"], ".jpg": [b"\xff\xd8\xff"], ".jpeg": [b"\xff\xd8\xff"],
         ".docx": [b"PK"], ".xlsx": [b"PK"], ".pptx": [b"PK"], ".webp": [b"RIFF"], ".gif": [b"GIF8"]}


def max_bytes() -> int:
    return current_app.config["MAX_UPLOAD_MB"] * 1024 * 1024


def clean_folder(value: str | None) -> str | None:
    return "/".join(p.strip() for p in (value or "").replace("\\", "/").split("/") if p.strip())[:300] or None


def ensure_folder(name: str | None, member_id: int | None = None):
    """Make sure a folder (and each parent) exists so it shows even when empty."""
    if not name:
        return
    parts = name.split("/")
    for i in range(1, len(parts) + 1):
        path = "/".join(parts[:i])
        if not DocumentFolder.query.filter_by(name=path).first():
            db.session.add(DocumentFolder(name=path, member_id=member_id if i == 1 else None, created_by_id=g.user.id))
            db.session.flush()


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"}


def read_upload(f, allowed: set[str] | None = None) -> tuple[bytes, str, str]:
    """Check an uploaded file and return (bytes, extension, sha256). Raises ApiError if unsuitable."""
    if f is None or not f.filename:
        raise ApiError("Choose a file to upload", 422)
    ext = os.path.splitext(f.filename)[1].lower()
    ok = allowed if allowed is not None else set(ALLOWED)
    if ext not in ok:
        kinds = "a photo or screenshot (JPG, PNG, WEBP, HEIC)" if ok == IMAGE_EXTS else "PDF, image, Word, Excel, CSV or text"
        raise ApiError(f"File type {ext or '(none)'} is not allowed. Use {kinds}.", 422)
    limit = max_bytes()
    blob = f.read(limit + 1)
    if len(blob) > limit:
        mb = current_app.config["MAX_UPLOAD_MB"]
        raise ApiError(f"Files must be {mb} MB or smaller. Keep bigger files in Google Drive and add the link.", 413)
    if not blob:
        raise ApiError("The file is empty", 422)
    if ext in MAGIC and not any(blob.startswith(m) for m in MAGIC[ext]):
        raise ApiError("The file's contents don't match its type", 422)
    return blob, ext, hashlib.sha256(blob).hexdigest()


def store_upload(blob: bytes, ext: str, digest: str, *, filename: str, title: str, category: str,
                 visibility: str, user_id: int, member_id: int | None = None, document_date=None) -> Document:
    doc = Document(title=title[:200], category=category, visibility=visibility, source="upload",
                   filename=os.path.basename(filename)[:255], content_type=ALLOWED[ext], size_bytes=len(blob),
                   sha256=digest, member_id=member_id, document_date=document_date, uploaded_by_id=user_id)
    db.session.add(doc)
    db.session.flush()
    db.session.add(DocumentFile(document_id=doc.id, data=blob,
                                thumb=make_thumb(blob) if ALLOWED[ext] in IMAGE_TYPES else None))
    return doc


def can_view(d: Document) -> bool:
    # a member can always see documents about themselves, e.g. their own payment receipts
    return (d.visibility == "members" or is_finance(g.user) or d.uploaded_by_id == g.user.id
            or (d.member_id is not None and d.member_id == g.user.member_id))


def doc_dict(d: Document) -> dict:
    return {
        "id": d.id, "title": d.title, "category": d.category, "description": d.description,
        "visibility": d.visibility, "source": d.source, "url": d.url, "filename": d.filename, "folder": d.folder,
        "content_type": d.content_type, "size_bytes": d.size_bytes, "document_date": d.document_date,
        "is_image": bool(d.source == "upload" and d.content_type in IMAGE_TYPES | {"image/gif"}),
        "member_id": d.member_id, "member_name": d.member.full_name if d.member else None,
        "investment_id": d.investment_id, "investment_name": d.investment.name if d.investment else None,
        "meeting_id": d.meeting_id, "meeting_title": d.meeting.title if d.meeting else None,
        "archived": d.archived, "uploaded_by": d.uploaded_by.member.full_name if d.uploaded_by.member else d.uploaded_by.email,
        "created_at": d.created_at,
    }


def _check_links(data):
    for key, model, label in (("member_id", Member, "member"), ("investment_id", Investment, "investment"),
                              ("meeting_id", Meeting, "meeting")):
        if data.get(key) and db.session.get(model, data[key]) is None:
            raise ApiError(f"That {label} doesn't exist", 422)


@bp.get("")
@login_required()
def list_documents():
    q = Document.query.filter(Document.archived.is_(request.args.get("archived") == "1"))
    for key in ("category",):
        if v := request.args.get(key):
            q = q.filter(getattr(Document, key) == v)
    if (folder := request.args.get("folder")) is not None and folder != "":
        if request.args.get("exact") == "1":
            q = q.filter(Document.folder == folder)
        else:
            q = q.filter(db.or_(Document.folder == folder, Document.folder.like(folder.replace("%", "") + "/%")))
    elif request.args.get("unfiled") == "1":
        q = q.filter(Document.folder.is_(None))
    for key in ("member_id", "investment_id", "meeting_id"):
        if v := request.args.get(key, type=int):
            q = q.filter(getattr(Document, key) == v)
    if not is_finance(g.user):
        q = q.filter(db.or_(Document.visibility == "members", Document.uploaded_by_id == g.user.id,
                            Document.member_id == g.user.member_id))
    rows = q.order_by(Document.folder.asc().nullsfirst(), Document.title).limit(2000).all()
    return jsonify([doc_dict(d) for d in rows])


def _visible(q):
    if not is_finance(g.user):
        q = q.filter(db.or_(Document.visibility == "members", Document.uploaded_by_id == g.user.id,
                            Document.member_id == g.user.member_id))
    return q


@bp.get("/folders")
@login_required()
def folders():
    """Every folder (including empty ones) with its document count, plus storage used by uploads."""
    counts = dict(_visible(db.session.query(Document.folder, db.func.count(Document.id))
                           .filter(Document.archived.is_(False))).group_by(Document.folder).all())
    known = {f.name: f for f in DocumentFolder.query.all()}
    names = set(known) | {n for n in counts if n}
    out = []
    for name in sorted(names, key=str.lower):
        f = known.get(name)
        total = sum(c for n, c in counts.items() if n and (n == name or n.startswith(name + "/")))
        out.append({"id": f.id if f else None, "folder": name, "count": counts.get(name, 0), "total": total,
                    "member_id": f.member_id if f else None, "depth": name.count("/")})
    used = db.session.query(db.func.coalesce(db.func.sum(Document.size_bytes), 0)).filter(
        Document.source == "upload").scalar()
    return jsonify({"folders": out, "unfiled": counts.get(None, 0), "storage_used_bytes": int(used),
                    "max_upload_mb": current_app.config["MAX_UPLOAD_MB"]})


@bp.post("/folders")
@login_required(*FINANCE_ROLES)
def create_folder():
    body = request.get_json(silent=True) or {}
    name = clean_folder(body.get("name"))
    if not name:
        raise ApiError("Give the folder a name", 422)
    if DocumentFolder.query.filter_by(name=name).first():
        raise ApiError("A folder with that name already exists", 409)
    ensure_folder(name, body.get("member_id"))
    audit("folder_created", "folder", None, name=name)
    db.session.commit()
    return jsonify({"folder": name}), 201


@bp.post("/folders/members")
@login_required(*FINANCE_ROLES)
def member_folders():
    """One folder per active member, named after them. Existing folders are left alone."""
    created = []
    for m in Member.query.filter_by(status="active").order_by(Member.full_name):
        name = clean_folder(m.full_name)
        if name and not DocumentFolder.query.filter_by(name=name).first():
            ensure_folder(name, m.id)
            created.append(name)
    audit("member_folders_created", "folder", None, created=created)
    db.session.commit()
    return jsonify({"created": created})


def _delete_documents(docs) -> tuple[int, int]:
    """Permanently delete documents and their files. Receipts attached to payments are kept."""
    linked = {d for (d,) in db.session.query(PaymentSubmission.receipt_document_id)
              .filter(PaymentSubmission.receipt_document_id.isnot(None))}
    deleted = kept = 0
    for d in docs:
        if d.id in linked:
            kept += 1
            continue
        DocumentFile.query.filter_by(document_id=d.id).delete()
        db.session.delete(d)
        deleted += 1
    return deleted, kept


@bp.delete("/folders")
@login_required(*ADMIN_ROLES)
def delete_folder():
    """Delete a folder, its sub-folders and every document inside them."""
    name = clean_folder(request.args.get("name"))
    if not name:
        raise ApiError("Which folder?", 422)
    under = db.or_(Document.folder == name, Document.folder.like(name.replace("%", "") + "/%"))
    deleted, kept = _delete_documents(Document.query.filter(under).all())
    DocumentFolder.query.filter(db.or_(DocumentFolder.name == name,
                                       DocumentFolder.name.like(name.replace("%", "") + "/%"))).delete(synchronize_session=False)
    audit("folder_deleted", "folder", None, name=name, documents_deleted=deleted, kept_payment_receipts=kept)
    db.session.commit()
    return jsonify({"deleted": deleted, "kept": kept})


@bp.post("/delete")
@login_required(*ADMIN_ROLES)
def delete_documents():
    """Delete chosen documents, or everything with {"all": true, "confirm": "DELETE"}. Cannot be undone."""
    body = request.get_json(silent=True) or {}
    if body.get("all"):
        if body.get("confirm") != "DELETE":
            raise ApiError('Type DELETE to confirm deleting every document', 422)
        docs = Document.query.all()
    else:
        ids = [int(i) for i in body.get("ids", []) if str(i).isdigit()]
        if not ids:
            raise ApiError("Choose at least one document", 422)
        docs = Document.query.filter(Document.id.in_(ids)).all()
    deleted, kept = _delete_documents(docs)
    if body.get("all"):
        still_used = {f for (f,) in db.session.query(Document.folder).filter(Document.folder.isnot(None)).distinct()}
        for f in DocumentFolder.query.all():
            if f.name not in still_used and not any(u.startswith(f.name + "/") for u in still_used):
                db.session.delete(f)
    audit("documents_deleted", "document", None, deleted=deleted, kept_payment_receipts=kept, all=bool(body.get("all")))
    db.session.commit()
    return jsonify({"deleted": deleted, "kept": kept})


# ---- image links: short-lived signed URLs so <img> tags (and the gallery) can load pictures ----

def _sign(doc_id: int) -> str:
    payload = {"d": doc_id, "u": g.user.id, "p": "doc", "exp": datetime.now(timezone.utc) + timedelta(hours=2)}
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


@bp.post("/view-links")
@login_required()
def view_links():
    ids = [int(i) for i in (request.get_json(silent=True) or {}).get("ids", []) if str(i).isdigit()][:500]
    out = {}
    for d in Document.query.filter(Document.id.in_(ids or [0])).all():
        if d.source == "upload" and can_view(d):
            t = _sign(d.id)
            out[d.id] = {"full": f"/api/documents/{d.id}/view?sig={t}", "thumb": f"/api/documents/{d.id}/view?sig={t}&size=thumb"}
    return jsonify(out)


@bp.get("/<int:doc_id>/view")
def view_file(doc_id):
    """Show a file inline (for the gallery). Access comes from the signed link, checked when it was issued."""
    try:
        p = jwt.decode(request.args.get("sig", ""), current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise ApiError("This link has expired. Reopen the page.", 403)
    if p.get("p") != "doc" or p.get("d") != doc_id:
        raise ApiError("Invalid link", 403)
    doc = db.session.get(Document, doc_id)
    f = db.session.get(DocumentFile, doc_id) if doc else None
    if f is None:
        raise ApiError("File not found", 404)
    small = request.args.get("size") == "thumb" and f.thumb
    data, mime = (f.thumb, "image/jpeg") if small else (f.data, doc.content_type)
    safe_name = (doc.filename or "file").replace('"', "")
    return Response(data, mimetype=mime, headers={
        "Content-Disposition": f'inline; filename="{safe_name}"',
        "Cache-Control": "private, max-age=3600",
    })


@bp.post("")
@login_required()
def add_document():
    is_upload = request.content_type and request.content_type.startswith("multipart/form-data")
    raw = request.form.to_dict() if is_upload else (request.get_json(silent=True) or {})
    if is_upload:  # form fields arrive as strings; drop empty ones so defaults apply
        raw = {k: v for k, v in raw.items() if v != ""}
    data = DocumentSchema().load(raw)
    _check_links(data)
    folder = clean_folder(data.get("folder"))
    doc = Document(title=data["title"], category=data["category"], description=data.get("description"),
                   visibility=data["visibility"], document_date=data.get("document_date"), folder=folder,
                   member_id=data.get("member_id"), investment_id=data.get("investment_id"),
                   meeting_id=data.get("meeting_id"), uploaded_by_id=g.user.id)
    blob = None
    if is_upload:
        f = request.files.get("file")
        blob, ext, digest = read_upload(f)
        dup = Document.query.filter_by(sha256=digest, archived=False).first()
        if dup and not data["confirm_duplicate"]:
            raise ApiError(f"This exact file is already stored as \"{dup.title}\"", 409, {"duplicate_of": dup.id})
        doc.source, doc.filename, doc.content_type = "upload", os.path.basename(f.filename)[:255], ALLOWED[ext]
        doc.size_bytes, doc.sha256 = len(blob), digest
    else:
        if not data.get("url"):
            raise ValidationError({"url": ["Paste the Google Drive or web link"]})
        doc.source, doc.url = "link", data["url"]
    db.session.add(doc)
    db.session.flush()
    ensure_folder(folder)
    if blob is not None:
        db.session.add(DocumentFile(document_id=doc.id, data=blob,
                                    thumb=make_thumb(blob) if doc.content_type in IMAGE_TYPES else None))
    audit("document_added", "document", doc.id, title=doc.title, source=doc.source, visibility=doc.visibility,
          size=doc.size_bytes)
    db.session.commit()
    return jsonify(doc_dict(doc)), 201


@bp.get("/<int:doc_id>/download")
@login_required()
def download(doc_id):
    doc = db.session.get(Document, doc_id)
    if doc is None or not can_view(doc):
        raise ApiError("Document not found", 404)
    if doc.source != "upload":
        raise ApiError("This document is a link; open it directly", 400)
    f = db.session.get(DocumentFile, doc.id)
    audit("document_downloaded", "document", doc.id)
    db.session.commit()
    safe_name = doc.filename.replace('"', "")
    return Response(f.data, mimetype=doc.content_type,
                    headers={"Content-Disposition": f'attachment; filename="{safe_name}"'})


@bp.post("/<int:doc_id>/archive")
@login_required()
def archive(doc_id):
    """Documents are archived, never deleted, so records stay traceable."""
    data = ReasonSchema().load(request.get_json(silent=True) or {})
    doc = db.session.get(Document, doc_id)
    if doc is None or not can_view(doc):
        raise ApiError("Document not found", 404)
    if not (is_finance(g.user) or doc.uploaded_by_id == g.user.id):
        raise ApiError("Only the uploader or the treasurer can archive this", 403)
    doc.archived = True
    audit("document_archived", "document", doc.id, reason=data["reason"])
    db.session.commit()
    return jsonify(doc_dict(doc))
