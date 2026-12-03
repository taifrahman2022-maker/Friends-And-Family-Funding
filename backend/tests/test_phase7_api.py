"""Phase 7 API: CSV import of past payments and the full backup export ('today' = 15 June 2026)."""
from io import BytesIO

import pytest

pytest.importorskip("flask_sqlalchemy")

CSV = ("member,amount,paid_on,method,reference,note\n"
       "Member One,2000,2026-05-03,bkash,BK-1,May booster\n"
       "one@faff.test,1000,2026-04-02,cash,,\n"
       "Member Two,1000,2026-01-05,nagad,NG-7,\n")


def test_import_preview_then_save_then_skip(client, as_treasurer, as_one, member_ids):
    r = client.post("/api/payments/import", json={"csv": CSV, "dry_run": True}, headers=as_treasurer)
    assert r.status_code == 200
    body = r.get_json()
    assert body["saved"] is False and body["summary"]["new"] == 3 and body["summary"]["new_total"] == "4000.00"
    assert client.get("/api/transactions", headers=as_one).get_json()["balances"]["total"] == "0.00"

    r = client.post("/api/payments/import", json={"csv": CSV, "dry_run": False}, headers=as_treasurer)
    assert r.status_code == 201 and r.get_json()["saved"] is True
    assert client.get("/api/transactions", headers=as_one).get_json()["balances"]["total"] == "4000.00"
    s = client.get(f"/api/members/{member_ids['one@faff.test']}", headers=as_one).get_json()["summary"]
    assert s["paid"] == "3000.00"

    # importing the same file again adds nothing
    r = client.post("/api/payments/import", json={"csv": CSV, "dry_run": False}, headers=as_treasurer)
    assert r.get_json()["summary"]["exists"] == 3 and r.get_json()["summary"]["new"] == 0
    assert client.get("/api/transactions", headers=as_one).get_json()["balances"]["total"] == "4000.00"


def test_import_with_errors_saves_nothing(client, as_treasurer, as_one):
    bad = CSV + "Nobody,1000,2026-01-01,cash,,\n"
    r = client.post("/api/payments/import", json={"csv": bad, "dry_run": False}, headers=as_treasurer)
    assert r.get_json()["saved"] is False and r.get_json()["summary"]["errors"] == 1
    assert client.get("/api/transactions", headers=as_one).get_json()["balances"]["total"] == "0.00"


def test_import_file_upload_and_permissions(client, as_treasurer, as_one):
    form = {"file": (BytesIO(CSV.encode()), "past.csv"), "dry_run": "true"}
    r = client.post("/api/payments/import", data=form, headers=as_treasurer, content_type="multipart/form-data")
    assert r.status_code == 200 and r.get_json()["summary"]["rows"] == 3
    assert client.post("/api/payments/import", json={"csv": CSV}, headers=as_one).status_code == 403


def test_backup_export(client, as_admin, as_treasurer):
    from openpyxl import load_workbook
    client.post("/api/payments/import", json={"csv": CSV, "dry_run": False}, headers=as_treasurer)
    r = client.get("/api/admin/backup.xlsx", headers=as_admin)
    assert r.status_code == 200
    wb = load_workbook(BytesIO(r.data))
    assert {"members", "transactions", "payment_submissions", "audit_logs"} <= set(wb.sheetnames)
    assert "document_files" not in wb.sheetnames
    assert "password_hash" not in [c.value for c in wb["users"][1]]
    assert wb["transactions"].max_row == 4  # header + 3 imported payments
    assert client.get("/api/admin/backup.xlsx", headers=as_treasurer).status_code == 403
