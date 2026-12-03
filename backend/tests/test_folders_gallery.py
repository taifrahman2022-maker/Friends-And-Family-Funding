"""Folders (one per member), permanent deletion, the 50 MB limit and gallery image links."""
from io import BytesIO

import pytest

pytest.importorskip("flask_sqlalchemy")


def png(color=(20, 90, 60), size=(1200, 900)):
    from PIL import Image
    b = BytesIO()
    Image.new("RGB", size, color).save(b, "PNG")
    return b.getvalue()


def upload(client, headers, data, name, folder=None, **extra):
    form = {"title": name, "category": "member_records", "file": (BytesIO(data), name), **extra}
    if folder:
        form["folder"] = folder
    return client.post("/api/documents", data=form, headers=headers, content_type="multipart/form-data")


def test_member_folders_and_custom_folders(client, as_treasurer, as_one, as_admin):
    r = client.post("/api/documents/folders/members", headers=as_treasurer)
    assert sorted(r.get_json()["created"]) == ["Admin Person", "Member One", "Member Two", "Treasurer Person"]
    assert client.post("/api/documents/folders/members", headers=as_treasurer).get_json()["created"] == []
    assert client.post("/api/documents/folders", json={"name": "Agreements"}, headers=as_treasurer).status_code == 201
    assert client.post("/api/documents/folders", json={"name": "Agreements"}, headers=as_treasurer).status_code == 409
    assert client.post("/api/documents/folders", json={"name": "X"}, headers=as_one).status_code == 403
    f = client.get("/api/documents/folders", headers=as_one).get_json()
    names = [x["folder"] for x in f["folders"]]
    assert "Agreements" in names and "Member One" in names
    assert next(x for x in f["folders"] if x["folder"] == "Member One")["member_id"] is not None
    assert f["max_upload_mb"] == 50


def test_upload_into_member_folder_with_thumbnail_and_gallery_link(client, as_treasurer, as_one):
    r = upload(client, as_treasurer, png(), "nid.png", folder="Member One")
    assert r.status_code == 201, r.get_json()
    doc = r.get_json()
    assert doc["is_image"] and doc["folder"] == "Member One"
    links = client.post("/api/documents/view-links", json={"ids": [doc["id"]]}, headers=as_one).get_json()
    link = links[str(doc["id"])]
    full = client.get(link["full"])
    thumb = client.get(link["thumb"])
    assert full.status_code == 200 and full.mimetype == "image/png" and "inline" in full.headers["Content-Disposition"]
    assert thumb.status_code == 200 and thumb.mimetype == "image/jpeg" and thumb.data[:3] == b"\xff\xd8\xff"
    assert client.get(f"/api/documents/{doc['id']}/view?sig=forged").status_code == 403
    listed = client.get("/api/documents?folder=Member One&exact=1", headers=as_one).get_json()
    assert [d["id"] for d in listed] == [doc["id"]]


def test_files_up_to_50mb(client, as_treasurer):
    big = b"%PDF" + b"0" * (12 * 1024 * 1024)  # 12 MB was refused before; now fine
    assert upload(client, as_treasurer, big, "statement.pdf").status_code == 201


def test_delete_selected_folder_and_everything(client, as_admin, as_treasurer, as_one, member_ids):
    a = upload(client, as_treasurer, png((1, 2, 3)), "a.png", folder="Member One").get_json()["id"]
    upload(client, as_treasurer, png((4, 5, 6)), "b.png", folder="Member One/2025")
    c = upload(client, as_treasurer, png((7, 8, 9)), "c.png", folder="Member Two").get_json()["id"]
    upload(client, as_treasurer, png((9, 9, 9)), "d.png")

    assert client.post("/api/documents/delete", json={"ids": [a]}, headers=as_treasurer).status_code == 403
    assert client.post("/api/documents/delete", json={"ids": [a]}, headers=as_admin).get_json()["deleted"] == 1

    r = client.delete("/api/documents/folders?name=Member One", headers=as_admin)
    assert r.get_json()["deleted"] == 1  # the file in the 2025 sub-folder
    names = [f["folder"] for f in client.get("/api/documents/folders", headers=as_one).get_json()["folders"]]
    assert "Member One" not in names and "Member One/2025" not in names and "Member Two" in names

    # a payment receipt survives "delete all"
    form = {"member_id": str(member_ids["two@faff.test"]), "amount": "1000", "paid_on": "2026-06-01",
            "method": "bkash", "receipt": (BytesIO(png((5, 5, 5))), "bk.png")}
    client.post("/api/payments", data=form, headers=as_admin, content_type="multipart/form-data")
    assert client.post("/api/documents/delete", json={"all": True}, headers=as_admin).status_code == 422
    r = client.post("/api/documents/delete", json={"all": True, "confirm": "DELETE"}, headers=as_admin).get_json()
    assert r["deleted"] == 2 and r["kept"] == 1
    left = client.get("/api/documents", headers=as_admin).get_json()
    assert len(left) == 1 and left[0]["category"] == "payment_receipts"
    assert c not in [d["id"] for d in left]
