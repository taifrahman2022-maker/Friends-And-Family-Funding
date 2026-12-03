from datetime import date
from decimal import Decimal

import pytest

from app.services.importer import parse_csv

MEMBERS = [{"id": 1, "full_name": "Kazi Islam", "email": "kazi@x.com"},
           {"id": 2, "full_name": "Taif Rahman", "email": None}]
TODAY = date(2026, 12, 3)


def test_parses_names_emails_ids_and_formats():
    text = ("﻿Name,Amount,Date,Method,TrxID,Note\n"
            "kazi islam,\"2,000\",05/05/2025,bKash,AB12,booster\n"
            "kazi@x.com,1000,2025-06-01,cash,,\n"
            "2,৳1000,1 Jul 2025,Bank,BANK-9,\n"
            ",,,,,\n")
    rows = parse_csv(text, MEMBERS, TODAY)
    assert len(rows) == 3
    assert all(not r["errors"] for r in rows)
    assert rows[0]["member_id"] == 1 and rows[0]["amount"] == Decimal("2000.00")
    assert rows[0]["paid_on"] == date(2025, 5, 5) and rows[0]["method"] == "bkash"
    assert rows[2]["member_id"] == 2 and rows[2]["method"] == "bank_transfer"


def test_row_errors_are_reported_not_raised():
    text = ("member,amount,paid_on,method,reference\n"
            "Nobody,1000,2025-05-01,cash,\n"
            "Kazi Islam,abc,2025-05-01,cash,\n"
            "Kazi Islam,1000,2027-01-01,cash,\n"
            "Kazi Islam,1000,2025-05-01,bkash,\n"
            "Kazi Islam,1000,2025-05-01,bkash,R1\n"
            "Taif Rahman,1000,2025-05-02,bkash,r1\n"
            "Kazi Islam,1000,2025-05-01,cheque,\n")
    rows = parse_csv(text, MEMBERS, TODAY)
    assert "No member" in rows[0]["errors"][0]
    assert "not a number" in rows[1]["errors"][0]
    assert "future" in rows[2]["errors"][0]
    assert "reference" in rows[3]["errors"][0]
    assert rows[4]["errors"] == []
    assert "twice" in rows[5]["errors"][0]
    assert "should be cash" in rows[6]["errors"][0]


def test_missing_columns_rejected():
    with pytest.raises(ValueError, match="Missing column"):
        parse_csv("who,how much\nKazi,1000\n", MEMBERS, TODAY)
