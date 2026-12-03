"""Changing login passwords: Admins for members, members for themselves. Old sessions stop working."""
import time

import pytest

pytest.importorskip("flask_sqlalchemy")

PW = "correct-horse-battery"


def login(client, email, pw=PW):
    return client.post("/api/auth/login", json={"email": email, "password": pw})


def uid(client, h, email):
    return next(u["id"] for u in client.get("/api/admin/users", headers=h).get_json() if u["email"] == email)


def test_admin_changes_member_password(client, as_admin, as_one):
    time.sleep(1.1)  # tokens carry whole seconds; make the change clearly newer than the old session
    r = client.patch(f"/api/admin/users/{uid(client, as_admin, 'one@faff.test')}",
                     json={"reset_password": "a-brand-new-pass"}, headers=as_admin)
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=as_one).status_code == 401  # signed out everywhere
    assert login(client, "one@faff.test").status_code == 401
    r = login(client, "one@faff.test", "a-brand-new-pass")
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.get_json()['token']}"}
    kinds = [n["kind"] for n in client.get("/api/notifications", headers=h).get_json()["items"]]
    assert "password_reset" in kinds


def test_password_rules(client, as_admin, as_one, as_treasurer):
    one = uid(client, as_admin, "one@faff.test")
    assert client.patch(f"/api/admin/users/{one}", json={"reset_password": "short"}, headers=as_admin).status_code == 422
    assert client.patch(f"/api/admin/users/{one}", json={"reset_password": "long-enough-pass"},
                        headers=as_treasurer).status_code == 403
    # members see who has a login, and Admins get the account id to change it
    m = client.get("/api/members", headers=as_admin).get_json()
    assert any(x["user_id"] == one for x in m)


def test_member_changes_own_password(client, as_one):
    time.sleep(1.1)
    bad = client.post("/api/auth/change-password", json={"current_password": "wrong-one-here", "new_password": "my-new-password"},
                      headers=as_one)
    assert bad.status_code == 400
    r = client.post("/api/auth/change-password", json={"current_password": PW, "new_password": "my-new-password"},
                    headers=as_one)
    assert r.status_code == 200 and r.get_json()["token"]
    fresh = {"Authorization": f"Bearer {r.get_json()['token']}"}
    assert client.get("/api/auth/me", headers=fresh).status_code == 200      # this device stays in
    assert client.get("/api/auth/me", headers=as_one).status_code == 401     # older sessions are out
    assert login(client, "one@faff.test", "my-new-password").status_code == 200
