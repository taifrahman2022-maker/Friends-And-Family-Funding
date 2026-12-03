"""PDF and Excel exports are built from plain dicts, so they can be tested without a database."""
from datetime import date
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from app.services.exports import to_pdf, to_xlsx

REPORT = {
    "title": "Monthly statement — May 2026",
    "period": {"from": date(2026, 5, 1), "to": date(2026, 5, 31)},
    "opening_balance": Decimal("40000.00"),
    "inflow": {"contribution": Decimal("20000.00")},
    "outflow": {"expense": Decimal("250.00")},
    "total_in": Decimal("20000.00"),
    "total_out": Decimal("250.00"),
    "closing_balance": Decimal("59750.00"),
    "members": [{"member": "Member One", "due": Decimal("2000.00"), "paid": Decimal("2000.00"),
                 "status": "paid", "total_outstanding": Decimal("0.00")}],
    "expenses": [{"date": date(2026, 5, 3), "category": "bank_charges",
                  "description": "Account maintenance fee", "amount": Decimal("250.00")}],
}


def test_pdf_export():
    data = to_pdf(REPORT)
    assert data[:4] == b"%PDF" and len(data) > 1500


def test_xlsx_export_values():
    ws = load_workbook(BytesIO(to_xlsx(REPORT))).active
    values = [c for row in ws.iter_rows(values_only=True) for c in row if c is not None]
    assert "Closing balance" in values and 59750.0 in values and "Member One" in values
