"""Phase 6 API: documents, meetings, notifications and reminders."""
from io import BytesIO

import pytest

pytest.importorskip("flask_sqlalchemy")

PDF = b"%PDF-1.4\n% test file\n"


def upload(client, headers, data=PDF, name="receipt.pdf", **fields):
    form = {"title": "May receipt", "category": "payment_receipts", **fields, "file": (BytesIO(data), name)}
    return client.post("/api/documents", data=form, headers=headers, content_type="multipart/form-data")


def test_upload_download_and_visibility(client, as_one, as_treasurer, login):
    r = upload(client, as_one, visibility="finance")
    assert r.status_code == 201, r.get_json()
    doc = r.get_json()
    assert doc["source"] == "upload" and doc["size_bytes"] == len(PDF)

    # uploader and treasurer can see it; another member cannot
    as_two = login("two@faff.test")
    assert [d["id"] for d in client.get("/api/documents", headers=as_two).get_json()] == []
    assert client.get(f"/api/documents/{doc['id']}/download", headers=as_two).status_code == 404
    dl = client.get(f"/api/documents/{doc['id']}/download", headers=as_treasurer)
    assert dl.status_code == 200 and dl.data == PDF
    assert "attachment" in dl.headers["Content-Disposition"]
    assert client.get(f"/api/documents/{doc['id']}/download").status_code == 401


def test_upload_rules(app, client, as_one):
    assert upload(client, as_one, name="virus.exe").status_code == 422
    assert upload(client, as_one, data=b"MZ not a pdf", name="fake.pdf").status_code == 422
    assert upload(client, as_one).status_code == 201
    assert upload(client, as_one).status_code == 409  # same file again
    assert upload(client, as_one, confirm_duplicate="true").status_code == 201
    app.config["MAX_UPLOAD_MB"] = 1  # the real limit is 50 MB; a small one keeps the test fast
    try:
        assert upload(client, as_one, data=b"%PDF" + b"0" * (1024 * 1024)).status_code == 413
    finally:
        app.config["MAX_UPLOAD_MB"] = 50


def test_drive_link_and_archive(client, as_one, as_treasurer, login):
    r = client.post("/api/documents", json={"title": "Group agreement", "category": "group_agreements",
                                            "url": "https://drive.google.com/file/d/abc/view"}, headers=as_treasurer)
    assert r.status_code == 201
    did = r.get_json()["id"]
    assert client.post(f"/api/documents/{did}/archive", json={"reason": "replaced by v2"},
                       headers=as_one).status_code == 403
    assert client.post(f"/api/documents/{did}/archive", json={"reason": "replaced by v2"},
                       headers=as_treasurer).status_code == 200
    assert client.get("/api/documents", headers=as_one).get_json() == []
    assert len(client.get("/api/documents?archived=1", headers=as_one).get_json()) == 1


def test_meeting_attendance_and_notifications(client, as_one, as_treasurer, member_ids):
    r = client.post("/api/meetings", json={"title": "June meeting", "scheduled_at": "2026-06-20T14:00:00+06:00",
                                           "location": "Dhanmondi"}, headers=as_treasurer)
    assert r.status_code == 201
    mid = r.get_json()["id"]
    assert client.post("/api/meetings", json={"title": "x meeting", "scheduled_at": "2026-06-20T14:00:00+06:00"},
                       headers=as_one).status_code == 403

    notes = client.get("/api/notifications", headers=as_one).get_json()
    assert notes["unread"] == 1 and notes["items"][0]["kind"] == "meeting_scheduled"

    r = client.put(f"/api/meetings/{mid}/attendance", json={"attendance": [
        {"member_id": member_ids["one@faff.test"], "status": "present"},
        {"member_id": member_ids["two@faff.test"], "status": "excused"}]}, headers=as_treasurer)
    assert r.status_code == 200 and r.get_json()["present"] == 1
    r = client.patch(f"/api/meetings/{mid}", json={"status": "held", "minutes": "Agreed to invest.",
                                                   "decisions": "Tea stall approved"}, headers=as_treasurer)
    assert r.status_code == 200
    assert client.get("/api/notifications", headers=as_one).get_json()["unread"] == 2

    assert client.post("/api/notifications/read", json={"all": True}, headers=as_one).get_json()["marked"] == 2
    assert client.get("/api/notifications", headers=as_one).get_json()["unread"] == 0


def test_payment_notifications(client, as_one, as_treasurer, as_admin, member_ids):
    pid = client.post("/api/payments", json={"amount": "1000", "paid_on": "2026-06-01", "method": "cash",
                                             "member_id": member_ids["one@faff.test"], "verify_now": False},
                      headers=as_admin).get_json()["id"]
    assert client.get("/api/notifications", headers=as_treasurer).get_json()["items"][0]["kind"] == "payment_submitted"
    client.post(f"/api/payments/{pid}/verify", json={}, headers=as_treasurer)
    assert client.get("/api/notifications", headers=as_one).get_json()["items"][0]["kind"] == "payment_verified"


def test_dues_reminders_only_to_members_behind(client, as_treasurer, member_ids):
    client.post("/api/payments", json={"member_id": member_ids["one@faff.test"], "amount": "7000",
                                       "paid_on": "2026-06-01", "method": "cash", "verify_now": True},
                headers=as_treasurer)
    r = client.post("/api/admin/reminders", json={"kind": "dues"}, headers=as_treasurer)
    assert r.get_json()["sent"] == 3  # everyone except the member who is fully paid


def test_folder_upload_keeps_folder_names(client, as_treasurer, as_one):
    for name, folder, data in (("jan.pdf", "Bank statements/2025", PDF + b"1"), ("feb.pdf", "Bank statements/2025", PDF + b"2"),
                               ("deed.pdf", "Agreements", PDF + b"3")):
        r = upload(client, as_treasurer, data=data, name=name, title=name, category="bank_statements", folder=folder)
        assert r.status_code == 201 and r.get_json()["folder"] == folder
    f = client.get("/api/documents/folders", headers=as_one).get_json()
    assert [(x["folder"], x["count"], x["total"]) for x in f["folders"]] == [
        ("Agreements", 1, 1), ("Bank statements", 0, 2), ("Bank statements/2025", 2, 2)]
    assert f["storage_used_bytes"] > 0
    assert len(client.get("/api/documents?folder=Bank statements", headers=as_one).get_json()) == 2
    assert len(client.get("/api/documents?folder=Agreements", headers=as_one).get_json()) == 1
