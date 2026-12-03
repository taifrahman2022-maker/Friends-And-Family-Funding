"""Document Center: uploaded files (kept in the database) and Google Drive / web links.

Files are never publicly reachable: every download checks the login and the document's visibility.
"""
import hashlib
import os

from flask import Blueprint, Response, g, jsonify, request
from marshmallow import ValidationError

from ..extensions import db
from ..models import Document, DocumentFile, Investment, Meeting, Member
from ..schemas import DocumentSchema, ReasonSchema
from ..utils.audit import audit
from ..utils.auth import is_finance, login_required
from ..utils.errors import ApiError

bp = Blueprint("documents", __name__, url_prefix="/api/documents")

MAX_BYTES = 5 * 1024 * 1024
ALLOWED = {
    ".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".heic": "image/heic", ".txt": "text/plain", ".csv": "text/csv",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
# Quick content checks so a renamed executable can't pass as a PDF or image
MAGIC = {".pdf": [b"%PDF"], ".png": [b"\x89PNG"], ".jpg": [b"\xff\xd8\xff"], ".jpeg": [b"\xff\xd8\xff"],
         ".docx": [b"PK"], ".xlsx": [b"PK"], ".webp": [b"RIFF"]}


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic"}


def read_upload(f, allowed: set[str] | None = None) -> tuple[bytes, str, str]:
    """Check an uploaded file and return (bytes, extension, sha256). Raises ApiError if unsuitable."""
    if f is None or not f.filename:
        raise ApiError("Choose a file to upload", 422)
    ext = os.path.splitext(f.filename)[1].lower()
    ok = allowed if allowed is not None else set(ALLOWED)
    if ext not in ok:
        kinds = "a photo or screenshot (JPG, PNG, WEBP, HEIC)" if ok == IMAGE_EXTS else "PDF, image, Word, Excel, CSV or text"
        raise ApiError(f"File type {ext or '(none)'} is not allowed. Use {kinds}.", 422)
    blob = f.read(MAX_BYTES + 1)
    if len(blob) > MAX_BYTES:
        raise ApiError("Files must be 5 MB or smaller. For bigger files, upload to Google Drive and add the link.", 413)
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
    db.session.add(DocumentFile(document_id=doc.id, data=blob))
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
        q = q.filter(db.or_(Document.folder == folder, Document.folder.like(folder.replace("%", "") + "/%")))
    for key in ("member_id", "investment_id", "meeting_id"):
        if v := request.args.get(key, type=int):
            q = q.filter(getattr(Document, key) == v)
    if not is_finance(g.user):
        q = q.filter(db.or_(Document.visibility == "members", Document.uploaded_by_id == g.user.id,
                            Document.member_id == g.user.member_id))
    rows = q.order_by(Document.folder.asc().nullsfirst(), Document.title).limit(2000).all()
    return jsonify([doc_dict(d) for d in rows])


@bp.get("/folders")
@login_required()
def folders():
    """Folder names with how many documents each holds, plus total storage used by uploads."""
    q = db.session.query(Document.folder, db.func.count(Document.id)).filter(Document.archived.is_(False))
    if not is_finance(g.user):
        q = q.filter(db.or_(Document.visibility == "members", Document.uploaded_by_id == g.user.id,
                            Document.member_id == g.user.member_id))
    rows = q.group_by(Document.folder).all()
    used = db.session.query(db.func.coalesce(db.func.sum(Document.size_bytes), 0)).filter(
        Document.source == "upload").scalar()
    return jsonify({
        "folders": sorted(({"folder": f, "count": n} for f, n in rows if f), key=lambda x: x["folder"].lower()),
        "unfiled": sum(n for f, n in rows if not f),
        "storage_used_bytes": int(used),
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
    folder = "/".join(p.strip() for p in (data.get("folder") or "").replace("\\", "/").split("/") if p.strip()) or None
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
    if blob is not None:
        db.session.add(DocumentFile(document_id=doc.id, data=blob))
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
