"""Admin and Accountant roles, the 15th–30th collection window, the monthly list and yearly summary.
TestConfig sets 'today' to 15 June 2026, so the window is open unless a test moves the date."""
from datetime import date

import pytest

pytest.importorskip("flask_sqlalchemy")


def user_id(client, headers, email):
    return next(u["id"] for u in client.get("/api/admin/users", headers=headers).get_json() if u["email"] == email)


def set_role(client, headers, uid, role):
    return client.patch(f"/api/admin/users/{uid}", json={"role": role}, headers=headers)


@pytest.fixture
def roles(client, as_admin, login):
    """two@ becomes Admin (by the Super Admin); one@ becomes Accountant (by that Admin)."""
    two = user_id(client, as_admin, "two@faff.test")
    assert set_role(client, as_admin, two, "admin").status_code == 200
    as_two = login("two@faff.test")
    one = user_id(client, as_two, "one@faff.test")
    assert set_role(client, as_two, one, "accountant").status_code == 200
    return {"admin": as_two, "accountant": login("one@faff.test")}


def test_only_super_admin_appoints_admins(client, as_admin, roles):
    treasurer = user_id(client, roles["admin"], "treasurer@faff.test")
    assert set_role(client, roles["admin"], treasurer, "admin").status_code == 403
    superadmin = user_id(client, roles["admin"], "admin@faff.test")
    assert set_role(client, roles["admin"], superadmin, "member").status_code == 403
    assert set_role(client, as_admin, treasurer, "admin").status_code == 200


def test_only_one_accountant(client, roles):
    treasurer = user_id(client, roles["admin"], "treasurer@faff.test")
    r = set_role(client, roles["admin"], treasurer, "accountant")
    assert r.status_code == 409 and "already the accountant" in r.get_json()["error"]


def test_admin_controls_everything_else(client, roles):
    assert client.get("/api/admin/audit-logs", headers=roles["admin"]).status_code == 200
    assert client.get("/api/admin/backup.xlsx", headers=roles["admin"]).status_code == 200
    r = client.post("/api/expenses", json={"expense_date": "2026-06-10", "category": "other", "amount": "10",
                                           "description": "Tea at meeting"}, headers=roles["admin"])
    assert r.status_code == 409 or r.status_code == 201  # allowed role (may fail only for lack of cash)


def test_accountant_records_only_inside_window(app, client, roles, member_ids, as_treasurer):
    acc = roles["accountant"]
    body = {"member_id": member_ids["treasurer@faff.test"], "amount": "1000", "paid_on": "2026-06-15",
            "method": "cash", "verify_now": True}
    assert client.post("/api/payments", json=body, headers=acc).status_code == 201

    pending = client.post("/api/payments", json={"amount": "1000", "paid_on": "2026-06-14", "method": "cash"},
                          headers=as_treasurer).get_json()["id"]
    app.config["FIXED_TODAY"] = date(2026, 6, 10)
    try:
        r = client.post("/api/payments", json={**body, "paid_on": "2026-06-09"}, headers=acc)
        assert r.status_code == 403 and "15th" in r.get_json()["error"]
        assert client.post(f"/api/payments/{pending}/verify", json={}, headers=acc).status_code == 403
        # outside the window the accountant can't record anything, even for themselves
        own = {"amount": "1000", "paid_on": "2026-06-09", "method": "cash"}
        assert client.post("/api/payments", json=own, headers=acc).status_code == 403
    finally:
        app.config["FIXED_TODAY"] = date(2026, 6, 15)
    assert client.post(f"/api/payments/{pending}/verify", json={}, headers=acc).status_code == 200


def test_accountant_cannot_do_treasurer_work(client, roles):
    acc = roles["accountant"]
    assert client.post("/api/expenses", json={"expense_date": "2026-06-10", "category": "other", "amount": "10",
                                              "description": "Tea at meeting"}, headers=acc).status_code == 403
    assert client.get("/api/admin/users", headers=acc).status_code == 403


def test_monthly_collection_list(client, as_one, as_treasurer, member_ids):
    r = client.get("/api/collection", headers=as_one).get_json()
    assert r["month"] == "2026-06" and r["is_current"] and r["window"]["open"]
    assert r["totals"]["expected"] == "8000.00" and r["totals"]["paid"] == 0  # June is a booster month
    assert r["can_record"] is False  # plain member
    client.post("/api/payments", json={"member_id": member_ids["one@faff.test"], "amount": "7000",
                                       "paid_on": "2026-06-15", "method": "cash", "verify_now": True},
                headers=as_treasurer)
    r = client.get("/api/collection", headers=as_treasurer).get_json()
    row = next(x for x in r["rows"] if x["member_id"] == member_ids["one@faff.test"])
    assert row["status"] == "paid" and row["received_this_month"] == "7000.00"
    assert r["totals"]["collected"] == "2000.00" and r["can_record"] is True
    may = client.get("/api/collection?month=2026-05", headers=as_one).get_json()
    assert may["totals"]["expected"] == "4000.00"  # normal month


def test_yearly_summary(client, as_one, as_treasurer, member_ids):
    client.post("/api/payments", json={"member_id": member_ids["one@faff.test"], "amount": "8000",
                                       "paid_on": "2026-06-15", "method": "cash", "verify_now": True},
                headers=as_treasurer)
    r = client.get("/api/summary/yearly?year=2026", headers=as_one).get_json()
    assert r["totals"]["year_total"] == "56000.00"   # 4 members x 14,000
    assert r["totals"]["due_to_date"] == "28000.00"  # Jan-Jun
    one = next(m for m in r["members"] if m["member_id"] == member_ids["one@faff.test"])
    assert one["outstanding_to_date"] == "0.00" and one["remaining_for_year"] == "6000.00"
    assert one["months"][6]["status"] == "paid"      # July paid in advance
    assert one["months"][7]["status"] == "upcoming"


def test_window_reminder_sent_once(client, as_one, member_ids):
    client.get("/api/dashboard", headers=as_one)
    client.get("/api/dashboard", headers=as_one)
    kinds = [n["kind"] for n in client.get("/api/notifications", headers=as_one).get_json()["items"]]
    assert kinds.count("dues_reminder") == 1
    d = client.get("/api/dashboard", headers=as_one).get_json()
    assert d["me"]["outstanding"] == "7000.00" and d["window"]["open"] is True
