"""Editing past payments (accountant) and the month-by-month payment history (everyone). 'Today' = 15 Jun 2026."""
from datetime import date

import pytest

pytest.importorskip("flask_sqlalchemy")


def record(client, headers, member_id, amount="1000", paid_on="2026-03-05", method="cash", **kw):
    r = client.post("/api/payments", json={"member_id": member_id, "amount": amount, "paid_on": paid_on,
                                           "method": method, **kw}, headers=headers)
    assert r.status_code == 201, r.get_json()
    return r.get_json()


@pytest.fixture
def acc(client, as_admin, login):
    uid = next(u["id"] for u in client.get("/api/admin/users", headers=as_admin).get_json()
               if u["email"] == "treasurer@faff.test")
    assert client.patch(f"/api/admin/users/{uid}", json={"role": "accountant"}, headers=as_admin).status_code == 200
    return login("treasurer@faff.test")


def balance(client, h):
    return client.get("/api/transactions", headers=h).get_json()["balances"]["total"]


def test_accountant_corrects_amount_and_member(client, acc, as_one, member_ids):
    one, two = member_ids["one@faff.test"], member_ids["two@faff.test"]
    p = record(client, acc, one, amount="2000")
    assert balance(client, acc) == "2000.00"

    r = client.patch(f"/api/payments/{p['id']}", json={"amount": "1500", "reason": "typo"}, headers=acc)
    assert r.status_code == 200 and r.get_json()["amount"] == "1500.00" and r.get_json()["edited_at"]
    assert balance(client, acc) == "1500.00"
    txns = client.get("/api/transactions", headers=acc).get_json()["transactions"]
    assert len(txns) == 3  # original, its reversal, corrected entry: nothing erased

    r = client.patch(f"/api/payments/{p['id']}", json={"member_id": two}, headers=acc)
    assert r.status_code == 200
    s1 = client.get(f"/api/members/{one}", headers=as_one).get_json()["summary"]
    s2 = client.get(f"/api/members/{two}", headers=as_one).get_json()["summary"]
    assert s1["paid"] == "0.00" and s2["paid"] == "1500.00"
    actions = [a["action"] for a in client.get("/api/admin/audit-logs", headers=login_admin(client)).get_json()]
    assert actions.count("payment_edited") == 2


def login_admin(client):
    r = client.post("/api/auth/login", json={"email": "admin@faff.test", "password": "correct-horse-battery"})
    return {"Authorization": f"Bearer {r.get_json()['token']}"}


def test_edit_rules(app, client, acc, as_one, member_ids):
    one = member_ids["one@faff.test"]
    p = record(client, acc, one, method="bkash", reference="AB1")
    record(client, acc, one, method="bkash", reference="AB2", paid_on="2026-03-06")
    assert client.patch(f"/api/payments/{p['id']}", json={"reference": "ab2"}, headers=acc).status_code == 409
    assert client.patch(f"/api/payments/{p['id']}", json={"amount": "5"}, headers=as_one).status_code == 403
    assert client.patch(f"/api/payments/{p['id']}", json={"paid_on": "2026-07-01"}, headers=acc).status_code == 422
    assert client.patch(f"/api/payments/{p['id']}", json={"method": "bank_transfer"}, headers=acc).status_code == 422
    app.config["FIXED_TODAY"] = date(2026, 6, 10)
    try:
        assert client.patch(f"/api/payments/{p['id']}", json={"amount": "900"}, headers=acc).status_code == 403
        # Admins can correct at any time
        assert client.patch(f"/api/payments/{p['id']}", json={"amount": "900"}, headers=login_admin(client)).status_code == 200
    finally:
        app.config["FIXED_TODAY"] = date(2026, 6, 15)


def test_accountant_can_delete_a_wrong_entry(client, acc, member_ids):
    p = record(client, acc, member_ids["one@faff.test"])
    r = client.post(f"/api/payments/{p['id']}/reverse", json={"reason": "entered twice"}, headers=acc)
    assert r.status_code == 200 and r.get_json()["status"] == "reversed"
    assert balance(client, acc) == "0.00"


def test_monthly_history_for_everyone(client, acc, as_one, member_ids):
    from io import BytesIO
    from PIL import Image
    b = BytesIO()
    Image.new("RGB", (50, 50), (1, 2, 3)).save(b, "PNG")
    form = {"member_id": str(member_ids["two@faff.test"]), "amount": "2000", "paid_on": "2026-05-04",
            "method": "nagad", "receipt": (BytesIO(b.getvalue()), "n.png")}
    client.post("/api/payments", data=form, headers=acc, content_type="multipart/form-data")
    record(client, acc, member_ids["one@faff.test"], amount="1000", paid_on="2026-05-20")
    record(client, acc, member_ids["one@faff.test"], amount="1000", paid_on="2026-04-02")

    months = client.get("/api/payments/months", headers=as_one).get_json()
    assert months[0]["month"] == "2026-01" and months[-1]["month"] == "2026-06"
    may = next(m for m in months if m["month"] == "2026-05")
    assert may["received"] == "3000.00" and may["payments"] == 2 and may["expected"] == "4000.00"
    assert next(m for m in months if m["month"] == "2026-06")["expected"] == "8000.00"  # June booster

    h = client.get("/api/payments/history?month=2026-05", headers=as_one).get_json()
    assert h["total"] == "3000.00" and [p["member_name"] for p in h["payments"]] == ["Member Two", "Member One"]
    assert h["payments"][0]["has_receipt"] and h["payments"][0]["receipt_document_id"] is None  # not their photo
    h2 = client.get("/api/payments/history?month=2026-05", headers=acc).get_json()
    assert h2["payments"][0]["receipt_document_id"] is not None


def test_receive_money_for_a_chosen_month(client, acc, as_one, member_ids):
    one = member_ids["one@faff.test"]
    # Jan-Jun are all unpaid; recording "for April" fills April, not January
    p = record(client, acc, one, amount="1000", paid_on="2026-06-15", for_period="2026-04")
    assert p["for_period"] == "2026-04"
    assert [a["period"] for a in p["allocations"]] == ["2026-04"]

    mm = client.get(f"/api/payments/member-month?member_id={one}&month=2026-04", headers=as_one).get_json()
    assert mm["status"] == "paid" and mm["paid"] == "1000.00" and mm["remaining"] == "0.00"
    assert [x["id"] for x in mm["payments"]] == [p["id"]] and mm["payments"][0]["for_this_month"] == "1000.00"
    jan = client.get(f"/api/payments/member-month?member_id={one}&month=2026-01", headers=as_one).get_json()
    assert jan["status"] == "unpaid" and jan["payments"] == []

    # more than the month needs: the rest goes to the oldest unpaid months
    q = record(client, acc, one, amount="2500", paid_on="2026-06-15", for_period="2026-05", confirm_duplicate=True)
    assert [a["period"] for a in q["allocations"]] == ["2026-05", "2026-01", "2026-02"]

    # moving a payment to another month re-spreads the same money
    r = client.patch(f"/api/payments/{p['id']}", json={"for_period": "2026-02"}, headers=acc)
    assert r.status_code == 200 and [a["period"] for a in r.get_json()["allocations"]] == ["2026-02", "2026-03"]
    assert client.get("/api/transactions", headers=acc).get_json()["balances"]["total"] == "3500.00"


def test_booster_month_correction_recalculates_dues(app, client, acc, as_one, member_ids):
    """The group started with May as a booster month by mistake; switching to June fixes existing dues."""
    from app.cli import sync_founding_rule
    from app.extensions import db
    from app.models import ContributionDue, ContributionRule
    from app.services.contributions import recompute_dues
    one = member_ids["one@faff.test"]
    with app.app_context():
        rule = ContributionRule.query.one()
        rule.booster_months = "5,11"
        db.session.commit()
        recompute_dues()
        db.session.commit()
    s = client.get(f"/api/members/{one}", headers=as_one).get_json()["summary"]
    assert s["months"][4]["amount_due"] == "2000.00" and s["months"][5]["amount_due"] == "1000.00"
    record(client, acc, one, amount="6000", paid_on="2026-06-15")  # Jan-May under the old rule
    with app.app_context():
        assert sync_founding_rule()  # config says 6,11
        db.session.commit()
        assert ContributionRule.query.one().booster_months == "6,11"
        assert sync_founding_rule() == []  # nothing more to do
    s = client.get(f"/api/members/{one}", headers=as_one).get_json()["summary"]
    assert s["months"][4]["amount_due"] == "1000.00" and s["months"][5]["amount_due"] == "2000.00"
    assert s["paid"] == "6000.00" and s["outstanding"] == "1000.00"
    assert s["months"][5]["status"] == "partial"  # June: 1,000 of 2,000
