"""Phase 5 API: proposals, voting, investments and profit distribution (4 test members, 'today' = 15 June 2026)."""
import pytest

pytest.importorskip("flask_sqlalchemy")


def propose(client, headers, **kw):
    body = {"title": "Invest in tea stall", "description": "Small tea stall near the university gate.",
            "business_name": "Gate Tea Stall", "amount_requested": "5000", "distribution_policy": "equal",
            "voting_deadline": "2026-06-30"}
    body.update(kw)
    return client.post("/api/proposals", json=body, headers=headers)


@pytest.fixture
def funded(client, as_treasurer, member_ids):
    """Put 7,000 in cash so there is money to invest."""
    r = client.post("/api/payments", json={"member_id": member_ids["one@faff.test"], "amount": "7000",
                                            "paid_on": "2026-06-01", "method": "cash", "verify_now": True},
                    headers=as_treasurer)
    assert r.status_code == 201


def approve(client, login, pid):
    for email in ("one@faff.test", "two@faff.test", "admin@faff.test"):
        r = client.post(f"/api/proposals/{pid}/vote", json={"choice": "yes"}, headers=login(email))
        assert r.status_code == 200
    return r.get_json()


def test_investment_proposal_needs_policy(client, as_one):
    r = propose(client, as_one, distribution_policy=None)
    assert r.status_code == 422


def test_majority_of_all_members_approves(client, as_one, login):
    pid = propose(client, as_one).get_json()["id"]
    r = client.post(f"/api/proposals/{pid}/vote", json={"choice": "yes"}, headers=as_one)
    assert r.get_json()["status"] == "open"
    r = client.post(f"/api/proposals/{pid}/vote", json={"choice": "yes"}, headers=login("two@faff.test"))
    assert r.get_json()["status"] == "open"  # 2 of 4 is not more than half
    r = client.post(f"/api/proposals/{pid}/vote", json={"choice": "yes"}, headers=login("admin@faff.test"))
    assert r.get_json()["status"] == "approved"
    assert len(r.get_json()["ballot"]) == 3
    # no more voting once decided
    assert client.post(f"/api/proposals/{pid}/vote", json={"choice": "no"},
                       headers=login("treasurer@faff.test")).status_code == 409


def test_vote_can_change_and_rejection_is_early(client, as_one, login):
    pid = propose(client, as_one).get_json()["id"]
    client.post(f"/api/proposals/{pid}/vote", json={"choice": "yes"}, headers=as_one)
    r = client.post(f"/api/proposals/{pid}/vote", json={"choice": "no"}, headers=as_one)
    assert r.get_json()["votes"] == {"yes": 0, "no": 1, "abstain": 0}
    r = client.post(f"/api/proposals/{pid}/vote", json={"choice": "no"}, headers=login("two@faff.test"))
    assert r.get_json()["status"] == "rejected"  # 2 no of 4: yes can no longer reach 3


def test_close_early_without_majority_rejects(client, as_one, as_treasurer):
    pid = propose(client, as_one).get_json()["id"]
    client.post(f"/api/proposals/{pid}/vote", json={"choice": "yes"}, headers=as_one)
    r = client.post(f"/api/proposals/{pid}/close", json={"reason": "Decided at the June meeting"}, headers=as_treasurer)
    assert r.get_json()["status"] == "rejected"


def test_full_investment_lifecycle(client, as_one, as_treasurer, login, funded):
    pid = propose(client, as_one).get_json()["id"]
    approve(client, login, pid)

    assert client.post("/api/investments", json={"proposal_id": pid, "start_date": "2026-06-10"},
                       headers=as_one).status_code == 403
    r = client.post("/api/investments", json={"proposal_id": pid, "start_date": "2026-06-10",
                                              "partners": "Rahim (operator)", "group_ownership_pct": "60"},
                    headers=as_treasurer)
    assert r.status_code == 201
    inv = r.get_json()
    assert inv["policy"]["policy"] == "equal"
    iid = inv["id"]

    entry = lambda **kw: client.post(f"/api/investments/{iid}/entries",  # noqa: E731
                                     json={"txn_date": "2026-06-11", "account": "cash", **kw}, headers=as_treasurer)
    assert entry(kind="capital_invested", amount="5000").status_code == 201
    assert entry(kind="capital_invested", amount="1").status_code == 409  # beyond the approved 5,000
    assert entry(kind="business_income", amount="3000").status_code == 201  # info only, no cash
    assert entry(kind="profit_received", amount="1000").status_code == 201

    bal = client.get("/api/transactions", headers=as_one).get_json()["balances"]
    assert bal["total"] == "3000.00"  # 7000 - 5000 + 1000

    prev = client.get(f"/api/investments/{iid}/distribution-preview?amount=1000", headers=as_one).get_json()
    assert [s["amount"] for s in prev["shares"]] == ["250.00"] * 4

    r = client.post(f"/api/investments/{iid}/distribute", json={"amount": "1000.01", "txn_date": "2026-06-12",
                                                                 "account": "cash"}, headers=as_treasurer)
    assert r.status_code == 409  # more than the profit received
    r = client.post(f"/api/investments/{iid}/distribute", json={"amount": "1000", "txn_date": "2026-06-12",
                                                                 "account": "cash"}, headers=as_treasurer)
    assert r.status_code == 201
    pos = r.get_json()["position"]
    assert pos["undistributed_profit"] == "0.00" and pos["capital_outstanding"] == "5000.00"
    assert pos["business_profit"] == "3000.00"
    assert client.get("/api/transactions", headers=as_one).get_json()["balances"]["total"] == "2000.00"

    # profit that has been paid out can't be reversed before the distribution
    profit = next(e for e in r.get_json()["entries"] if e["kind"] == "profit_received")
    assert client.post(f"/api/investments/{iid}/entries/{profit['id']}/reverse", json={"reason": "wrong amount"},
                       headers=as_treasurer).status_code == 409
    # and investment ledger rows can't be reversed from the general ledger page
    txns = client.get("/api/transactions?type=investment_out", headers=as_one).get_json()["transactions"]
    assert client.post(f"/api/transactions/{txns[0]['id']}/reverse", json={"reason": "testing it"},
                       headers=as_treasurer).status_code == 409

    dist = next(e for e in r.get_json()["entries"] if e["kind"] == "profit_distributed")
    r = client.post(f"/api/investments/{iid}/entries/{dist['id']}/reverse", json={"reason": "Paid in wrong month"},
                    headers=as_treasurer)
    assert r.status_code == 200
    assert client.get("/api/transactions", headers=as_one).get_json()["balances"]["total"] == "3000.00"


def test_reinvest_policy_blocks_distribution(client, as_one, as_treasurer, login, funded):
    pid = propose(client, as_one, distribution_policy="reinvest").get_json()["id"]
    approve(client, login, pid)
    iid = client.post("/api/investments", json={"proposal_id": pid, "start_date": "2026-06-10"},
                      headers=as_treasurer).get_json()["id"]
    client.post(f"/api/investments/{iid}/entries", json={"kind": "profit_received", "amount": "100",
                                                         "txn_date": "2026-06-11", "account": "cash"}, headers=as_treasurer)
    r = client.post(f"/api/investments/{iid}/distribute", json={"amount": "100", "txn_date": "2026-06-12",
                                                                 "account": "cash"}, headers=as_treasurer)
    assert r.status_code == 409


def test_unapproved_proposal_cannot_become_investment(client, as_one, as_treasurer):
    pid = propose(client, as_one).get_json()["id"]
    r = client.post("/api/investments", json={"proposal_id": pid, "start_date": "2026-06-10"}, headers=as_treasurer)
    assert r.status_code == 409
