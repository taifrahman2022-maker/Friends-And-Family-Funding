"""Parse a CSV of past payments. Pure Python (no database), so it can be unit-tested on its own.

Expected columns (header row required, any order, case-insensitive):
    member, amount, paid_on, method, reference, note
`member` may be the full name, the email, or the member number.
"""
import csv
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .finance import ZERO, money

MAX_ROWS = 2000
METHOD_ALIASES = {
    "cash": "cash", "bkash": "bkash", "b-kash": "bkash", "nagad": "nagad",
    "bank": "bank_transfer", "bank transfer": "bank_transfer", "bank_transfer": "bank_transfer",
    "transfer": "bank_transfer", "other": "other",
}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y")
HEADER_ALIASES = {
    "member": "member", "name": "member", "member name": "member", "email": "member",
    "amount": "amount", "amount (bdt)": "amount", "taka": "amount",
    "paid_on": "paid_on", "date": "paid_on", "paid on": "paid_on", "payment date": "paid_on",
    "method": "method", "payment method": "method",
    "reference": "reference", "trxid": "reference", "transaction id": "reference", "ref": "reference",
    "note": "note", "notes": "note", "comment": "note",
}
TEMPLATE = "member,amount,paid_on,method,reference,note\nKazi Islam,2000,2025-06-05,bkash,9F3K2LQ7XZ,June 2025 booster\n"


def parse_date(text: str) -> date | None:
    text = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_csv(text: str, members: list[dict], today: date) -> list[dict]:
    """Return one dict per data row: {row, member_id, member, amount, paid_on, method, reference, note, errors}.

    `members` is [{"id", "full_name", "email"}]. Nothing is saved here.
    """
    text = text.lstrip("﻿")  # Excel adds a BOM to UTF-8 CSVs
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        raise ValueError("The file is empty")
    cols = {}
    for i, h in enumerate(header):
        key = HEADER_ALIASES.get(h.strip().lower())
        if key and key not in cols:
            cols[key] = i
    missing = [c for c in ("member", "amount", "paid_on") if c not in cols]
    if missing:
        raise ValueError(f"Missing column(s): {', '.join(missing)}. Expected: member, amount, paid_on, method, reference, note")

    by_name = {m["full_name"].strip().lower(): m for m in members}
    by_email = {(m.get("email") or "").strip().lower(): m for m in members if m.get("email")}
    by_id = {str(m["id"]): m for m in members}
    seen_refs = set()
    rows = []
    for n, raw in enumerate(reader, start=2):  # row 1 is the header
        if not any(cell.strip() for cell in raw):
            continue
        if len(rows) >= MAX_ROWS:
            raise ValueError(f"Too many rows; import at most {MAX_ROWS} at a time")
        get = lambda k: raw[cols[k]].strip() if k in cols and cols[k] < len(raw) else ""  # noqa: E731
        errors = []
        who = get("member")
        m = by_id.get(who) or by_email.get(who.lower()) or by_name.get(who.lower())
        if not m:
            errors.append(f"No member called '{who}'")
        amount = None
        try:
            amount = money(get("amount").replace(",", "").replace("৳", "").replace("Tk", "").strip())
            if amount <= ZERO:
                errors.append("Amount must be more than 0")
        except (InvalidOperation, ValueError):
            errors.append(f"Amount '{get('amount')}' is not a number")
        paid_on = parse_date(get("paid_on"))
        if paid_on is None:
            errors.append(f"Date '{get('paid_on')}' not understood (use YYYY-MM-DD)")
        elif paid_on > today:
            errors.append("Date is in the future")
        method_raw = get("method").lower() or "cash"
        method = METHOD_ALIASES.get(method_raw)
        if method is None:
            errors.append(f"Method '{get('method')}' should be cash, bkash, nagad, bank or other")
        reference = get("reference") or None
        if method and method != "cash" and not reference:
            errors.append("Non-cash payments need the transaction ID / reference")
        if reference and method:
            key = (method, reference.lower())
            if key in seen_refs:
                errors.append("Same reference appears twice in this file")
            seen_refs.add(key)
        rows.append({
            "row": n, "member_id": m["id"] if m else None, "member": m["full_name"] if m else who,
            "amount": amount, "paid_on": paid_on, "method": method, "reference": reference,
            "note": get("note")[:1000] or None, "errors": errors,
        })
    if not rows:
        raise ValueError("No payment rows found under the header")
    return rows
