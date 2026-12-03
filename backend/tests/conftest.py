from datetime import date

import pytest


@pytest.fixture
def app():
    pytest.importorskip("flask_sqlalchemy", reason="API tests need requirements.txt installed")
    from werkzeug.security import generate_password_hash

    from app import create_app
    from app.cli import ensure_default_rule
    from app.config import TestConfig
    from app.extensions import db
    from app.models import Member, User

    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        ensure_default_rule()
        people = [
            ("Admin Person", "admin@faff.test", "super_admin"),
            ("Treasurer Person", "treasurer@faff.test", "treasurer"),
            ("Member One", "one@faff.test", "member"),
            ("Member Two", "two@faff.test", "member"),
        ]
        for name, email, role in people:
            m = Member(full_name=name, email=email, joined_on=date(2026, 1, 1), is_founding=True)
            db.session.add(m)
            db.session.flush()
            db.session.add(User(email=email, role=role, member_id=m.id,
                                password_hash=generate_password_hash("correct-horse-battery")))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(client):
    def _login(email):
        r = client.post("/api/auth/login", json={"email": email, "password": "correct-horse-battery"})
        assert r.status_code == 200, r.get_json()
        return {"Authorization": f"Bearer {r.get_json()['token']}"}
    return _login


@pytest.fixture
def as_admin(login):
    return login("admin@faff.test")


@pytest.fixture
def as_treasurer(login):
    return login("treasurer@faff.test")


@pytest.fixture
def as_one(login):
    return login("one@faff.test")


@pytest.fixture
def member_ids(app):
    from app.models import Member
    with app.app_context():
        return {m.email: m.id for m in Member.query.all()}
