"""End-to-end API tests (SQLite in memory). Tests run 'on' 15 June 2026 (TestConfig.FIXED_TODAY)."""
import pytest

pytest.importorskip("flask_sqlalchemy")

# Jan-Apr 4 x 1,000 + May booster 2,000 + June 1,000
EXPECTED_BY_JUNE = "7000.00"


def pay(client, headers, **kw):
    body = {"amount": "1000", "paid_on": "2026-06-01", "method": "cash"}
    body.update(kw)
    return client.post("/api/payments", json=body, headers=headers)


def summary(client, headers, member_id):
    return client.get(f"/api/members/{member_id}", headers=headers).get_json()["summary"]


def balance(client, headers):
    return client.get("/api/transactions", headers=headers).get_json()["balances"]


def test_health(client):
    assert client.get("/api/health").get_json() == {"status": "ok"}


def test_requires_login(client):
    assert client.get("/api/dashboard").status_code == 401


def test_wrong_password_and_lockout(client):
    for _ in range(5):
        r = client.post("/api/auth/login", json={"email": "one@faff.test", "password": "wrong-password"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": "one@faff.test", "password": "correct-horse-battery"})
    assert r.status_code == 429


def test_dues_generated_automatically(client, as_one, member_ids):
    s = summary(client, as_one, member_ids["one@faff.test"])
    assert s["expected"] == EXPECTED_BY_JUNE
    assert [m["amount_due"] for m in s["months"]][4] == "2000.00"  # May booster
    assert s["outstanding"] == EXPECTED_BY_JUNE


def test_recorded_payment_is_verified_and_partial(client, as_one, as_treasurer, member_ids):
    one = member_ids["one@faff.test"]
    r = pay(client, as_treasurer, member_id=one, amount="1500", method="bkash", reference="BK123")
    assert r.status_code == 201 and r.get_json()["status"] == "verified"
    assert r.get_json()["allocations"] == [{"period": "2026-01", "amount": "1000.00"},
                                           {"period": "2026-02", "amount": "500.00"}]
    bal = balance(client, as_treasurer)
    assert bal["total"] == "1500.00" and bal["by_account"]["bkash"] == "1500.00"
    s = summary(client, as_one, one)
    assert s["paid"] == "1500.00" and s["outstanding"] == "5500.00"
    assert s["months"][1]["status"] == "partial"


def test_members_cannot_record_payments(client, as_one, member_ids):
    r = pay(client, as_one)
    assert r.status_code == 403 and "accountant" in r.get_json()["error"]
    assert pay(client, as_one, member_id=member_ids["two@faff.test"]).status_code == 403


def test_only_bkash_nagad_and_cash(client, as_treasurer, member_ids):
    r = pay(client, as_treasurer, member_id=member_ids["one@faff.test"], method="bank_transfer", reference="B1")
    assert r.status_code == 422


def test_duplicate_reference_blocked(client, as_treasurer, member_ids):
    one = member_ids["one@faff.test"]
    assert pay(client, as_treasurer, member_id=one, method="nagad", reference="NG-1").status_code == 201
    assert pay(client, as_treasurer, member_id=one, method="nagad", reference="ng-1", amount="500").status_code == 409


def test_similar_payment_needs_confirmation(client, as_treasurer, member_ids):
    one = member_ids["one@faff.test"]
    assert pay(client, as_treasurer, member_id=one).status_code == 201
    assert pay(client, as_treasurer, member_id=one).status_code == 409
    assert pay(client, as_treasurer, member_id=one, confirm_duplicate=True).status_code == 201


def test_bkash_needs_reference_or_screenshot(client, as_treasurer, member_ids):
    from io import BytesIO
    one = member_ids["one@faff.test"]
    assert pay(client, as_treasurer, member_id=one, method="bkash").status_code == 422
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    form = {"member_id": str(one), "amount": "1000", "paid_on": "2026-06-01", "method": "bkash",
            "receipt": (BytesIO(png), "bkash.png")}
    r = client.post("/api/payments", data=form, headers=as_treasurer, content_type="multipart/form-data")
    assert r.status_code == 201, r.get_json()
    doc_id = r.get_json()["receipt_document_id"]
    assert doc_id
    # the member can see their own receipt; another member cannot
    assert client.get(f"/api/documents/{doc_id}/download", headers=as_one_headers(client)).status_code == 200
    assert client.get(f"/api/documents/{doc_id}/download", headers=login_as(client, "two@faff.test")).status_code == 404
    bad = {**form, "receipt": (BytesIO(b"%PDF-1.4"), "x.pdf"), "confirm_duplicate": "true"}
    assert client.post("/api/payments", data=bad, headers=as_treasurer,
                       content_type="multipart/form-data").status_code == 422


def login_as(client, email):
    r = client.post("/api/auth/login", json={"email": email, "password": "correct-horse-battery"})
    return {"Authorization": f"Bearer {r.get_json()['token']}"}


def as_one_headers(client):
    return login_as(client, "one@faff.test")


def test_cannot_verify_own_payment(client, as_treasurer, member_ids):
    r = pay(client, as_treasurer, member_id=member_ids["treasurer@faff.test"])
    pid = r.get_json()["id"]
    assert client.post(f"/api/payments/{pid}/verify", json={}, headers=as_treasurer).status_code == 403


def test_treasurer_manual_entry_and_reversal(client, as_treasurer, member_ids):
    one = member_ids["one@faff.test"]
    r = pay(client, as_treasurer, member_id=one, amount="7000", verify_now=True)
    assert r.status_code == 201 and r.get_json()["status"] == "verified"
    assert summary(client, as_treasurer, one)["outstanding"] == "0.00"

    pid = r.get_json()["id"]
    assert client.post(f"/api/payments/{pid}/reverse", json={"reason": "x"}, headers=as_treasurer).status_code == 422
    r = client.post(f"/api/payments/{pid}/reverse", json={"reason": "Entered for wrong member"}, headers=as_treasurer)
    assert r.status_code == 200 and r.get_json()["status"] == "reversed"
    assert summary(client, as_treasurer, one)["outstanding"] == EXPECTED_BY_JUNE
    data = client.get("/api/transactions", headers=as_treasurer).get_json()
    assert data["balances"]["total"] == "0.00"
    assert len(data["transactions"]) == 2  # original + reversal, nothing erased
    # contributions can only be reversed from the payments page
    contrib = next(t for t in data["transactions"] if t["txn_type"] == "contribution")
    assert client.post(f"/api/transactions/{contrib['id']}/reverse", json={"reason": "again please"},
                       headers=as_treasurer).status_code == 409


def test_advance_payment_becomes_credit_then_applies(client, as_treasurer, member_ids):
    one = member_ids["one@faff.test"]
    pay(client, as_treasurer, member_id=one, amount="9000", verify_now=True)
    s = summary(client, as_treasurer, one)
    assert s["outstanding"] == "0.00" and s["credit"] == "2000.00"
    # Treasurer generates the rest of the year: credit covers July and August
    assert client.post("/api/admin/dues/generate", json={"through": "2026-12"}, headers=as_treasurer).status_code == 200
    s = summary(client, as_treasurer, one)
    assert s["credit"] == "2000.00" and s["outstanding"] == "0.00"  # still an advance until those months arrive
    statuses = {m["period"]: m["status"] for m in s["months"]}
    assert statuses["2026-07"] == "paid" and statuses["2026-08"] == "paid" and statuses["2026-09"] == "upcoming"


def test_expense_and_reversal(client, as_treasurer, as_one, member_ids):
    pay(client, as_treasurer, member_id=member_ids["one@faff.test"], amount="3000", verify_now=True)
    r = client.post("/api/expenses", json={"expense_date": "2026-06-10", "category": "bank_charges",
                                           "amount": "250.50", "description": "Account maintenance fee"},
                    headers=as_treasurer)
    assert r.status_code == 201
    assert client.post("/api/expenses", json={"expense_date": "2026-06-10", "category": "other", "amount": "1",
                                              "description": "nope"}, headers=as_one).status_code == 403
    assert balance(client, as_treasurer)["total"] == "2749.50"
    txn_id = r.get_json()["transaction_id"]
    assert client.post(f"/api/transactions/{txn_id}/reverse", json={"reason": "Bank refunded the fee"},
                       headers=as_treasurer).status_code == 201
    assert balance(client, as_treasurer)["total"] == "3000.00"
    assert client.get("/api/expenses", headers=as_one).get_json()[0]["voided"] is True
    # second reversal is refused
    assert client.post(f"/api/transactions/{txn_id}/reverse", json={"reason": "Bank refunded the fee"},
                       headers=as_treasurer).status_code == 400


def test_transfer_moves_money_between_accounts(client, as_treasurer, member_ids):
    pay(client, as_treasurer, member_id=member_ids["one@faff.test"], amount="5000", verify_now=True)
    r = client.post("/api/transactions/transfer", json={"from_account": "cash", "to_account": "bank",
                                                        "amount": "4000", "txn_date": "2026-06-12"},
                    headers=as_treasurer)
    assert r.status_code == 201
    bal = balance(client, as_treasurer)
    assert bal["total"] == "5000.00"
    assert bal["by_account"]["cash"] == "1000.00" and bal["by_account"]["bank"] == "4000.00"


def test_ledger_rows_cannot_be_edited(app):
    from app.extensions import db
    from app.models import ImmutableRecordError, Transaction, User
    from app.services import ledger
    from datetime import date
    with app.app_context():
        user = User.query.first()
        t = ledger.post(txn_type="deposit", direction="in", amount="100", txn_date=date(2026, 6, 1),
                        description="Interest", account="bank", user=user)
        db.session.commit()
        t.amount = 999
        with pytest.raises(ImmutableRecordError):
            db.session.commit()
        db.session.rollback()
        with pytest.raises(ImmutableRecordError):
            db.session.delete(db.session.get(Transaction, t.id))
            db.session.commit()


def test_dashboard_and_reports(client, as_treasurer, as_one, member_ids):
    pay(client, as_treasurer, member_id=member_ids["one@faff.test"], amount="7000", verify_now=True)
    d = client.get("/api/dashboard", headers=as_one).get_json()
    assert d["available_cash"] == "7000.00"
    assert d["expected_ytd"] == "28000.00"  # 4 members x 7,000
    assert d["collected_ytd"] == "7000.00"
    assert len(d["members_behind"]) == 3
    rep = client.get("/api/reports?kind=annual&year=2026", headers=as_one).get_json()
    assert rep["closing_balance"] == "7000.00"
    pdf = client.get("/api/reports/export?kind=monthly&year=2026&month=5&format=pdf", headers=as_one)
    assert pdf.status_code == 200 and pdf.data[:4] == b"%PDF"
    xlsx = client.get("/api/reports/export?kind=annual&year=2026&format=xlsx", headers=as_one)
    assert xlsx.status_code == 200 and xlsx.data[:2] == b"PK"


def test_invitation_flow(client, as_admin, as_one):
    r = client.post("/api/members", json={"full_name": "New Person", "joined_on": "2026-06-01"}, headers=as_admin)
    assert r.status_code == 201
    mid = r.get_json()["id"]
    assert client.post("/api/members", json={"full_name": "X", "joined_on": "2026-06-01"},
                       headers=as_one).status_code == 403
    r = client.post("/api/admin/invitations", json={"member_id": mid, "email": "new@faff.test"}, headers=as_admin)
    assert r.status_code == 201
    token = r.get_json()["link"].split("token=")[1]
    assert client.get(f"/api/auth/invite/{token}").get_json()["member_name"] == "New Person"
    assert client.post("/api/auth/accept-invite", json={"token": token, "password": "short"}).status_code == 422
    r = client.post("/api/auth/accept-invite", json={"token": token, "password": "a-long-new-password"})
    assert r.status_code == 201
    assert client.post("/api/auth/accept-invite", json={"token": token, "password": "a-long-new-password"}).status_code == 404
    r = client.post("/api/auth/login", json={"email": "new@faff.test", "password": "a-long-new-password"})
    assert r.status_code == 200 and r.get_json()["user"]["role"] == "member"


def test_audit_log_records_actions(client, as_admin, as_treasurer, member_ids):
    pay(client, as_treasurer, member_id=member_ids["one@faff.test"], verify_now=True)
    actions = [a["action"] for a in client.get("/api/admin/audit-logs", headers=as_admin).get_json()]
    assert "payment_recorded" in actions and "payment_verified" in actions
    assert client.get("/api/admin/audit-logs", headers=as_treasurer).status_code == 403
