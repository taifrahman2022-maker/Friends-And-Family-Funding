"""Pure money logic for Friends And Family Funding.

Nothing in this module touches the database, so every rule that decides
how much someone owes or has paid can be unit-tested on its own.
All amounts are Decimal and are rounded to 2 places (BDT paisa).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Sequence

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value) -> Decimal:
    """Convert anything number-like to a 2-place Decimal. Never use float for money."""
    if isinstance(value, float):
        # floats are rejected so a rounding bug can't sneak in from JSON parsing
        raise TypeError("Use str or Decimal for money, not float")
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


# --------------------------------------------------------------------------
# Contribution rules
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Rule:
    """A contribution rule that applies from `effective_from` (first of a month)."""
    effective_from: date
    normal_amount: Decimal
    booster_amount: Decimal
    booster_months: tuple[int, ...] = (5, 11)


def month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1)


def iter_months(start: date, end: date) -> Iterable[date]:
    """First-of-month dates from start to end inclusive."""
    cur, last = month_start(start), month_start(end)
    while cur <= last:
        yield cur
        cur = add_months(cur, 1)


def rule_for(period: date, rules: Sequence[Rule]) -> Rule | None:
    """The latest rule whose effective_from is on or before `period`."""
    applicable = [r for r in rules if r.effective_from <= period]
    return max(applicable, key=lambda r: r.effective_from) if applicable else None


def expected_for_month(period: date, rules: Sequence[Rule]) -> tuple[Decimal, str] | None:
    """(amount, kind) a member owes for one month. Booster REPLACES the normal payment."""
    rule = rule_for(period, rules)
    if rule is None:
        return None
    if period.month in rule.booster_months:
        return money(rule.booster_amount), "booster"
    return money(rule.normal_amount), "normal"


def build_schedule(joined_on: date, through: date, rules: Sequence[Rule]) -> list[tuple[date, Decimal, str]]:
    """Every (period, amount, kind) a member owes from the month they joined through `through`."""
    out = []
    for period in iter_months(joined_on, through):
        exp = expected_for_month(period, rules)
        if exp is not None:
            out.append((period, exp[0], exp[1]))
    return out


def annual_expected(year: int, rules: Sequence[Rule]) -> Decimal:
    """Expected contribution for one member for a full calendar year."""
    return sum(
        (amt for _, amt, _ in build_schedule(date(year, 1, 1), date(year, 12, 1), rules)),
        ZERO,
    )


# --------------------------------------------------------------------------
# Payment allocation (partial payments, advances)
# --------------------------------------------------------------------------

@dataclass
class OpenDue:
    due_id: int
    period: date
    outstanding: Decimal


@dataclass
class AllocationResult:
    allocations: list[tuple[int, Decimal]] = field(default_factory=list)  # (due_id, amount)
    leftover: Decimal = ZERO  # unallocated credit (paid in advance)


def allocate(amount: Decimal, open_dues: Sequence[OpenDue], prefer_period: date | None = None) -> AllocationResult:
    """Spread a payment over open dues, oldest month first.

    If the payment was recorded for a particular month (`prefer_period`), that month is filled first.
    Whatever is left after all open dues are covered stays as member credit
    and is applied automatically when later months' dues are generated.
    """
    remaining = money(amount)
    if remaining < ZERO:
        raise ValueError("Cannot allocate a negative amount")
    result = AllocationResult()
    order = sorted(open_dues, key=lambda d: (d.period != prefer_period, d.period, d.due_id))
    for due in order:
        if remaining <= ZERO:
            break
        if due.outstanding <= ZERO:
            continue
        take = min(remaining, money(due.outstanding))
        result.allocations.append((due.due_id, take))
        remaining -= take
    result.leftover = money(remaining)
    return result


def due_status(amount_due: Decimal, paid: Decimal) -> str:
    paid, amount_due = money(paid), money(amount_due)
    if paid <= ZERO:
        return "unpaid"
    if paid < amount_due:
        return "partial"
    return "paid"


# --------------------------------------------------------------------------
# Ledger
# --------------------------------------------------------------------------

def ledger_balance(entries: Iterable[tuple[str, Decimal]]) -> Decimal:
    """Sum of ledger entries given as (direction, amount); direction is 'in' or 'out'."""
    total = ZERO
    for direction, amount in entries:
        if direction == "in":
            total += money(amount)
        elif direction == "out":
            total -= money(amount)
        else:
            raise ValueError(f"Unknown direction {direction!r}")
    return money(total)


def opposite(direction: str) -> str:
    return {"in": "out", "out": "in"}[direction]


def transaction_reference(year: int, sequence: int) -> str:
    """Human-readable, unique reference such as TXN-2026-000042."""
    return f"TXN-{year}-{sequence:06d}"


# --------------------------------------------------------------------------
# Voting (Phase 5)
# --------------------------------------------------------------------------

def vote_outcome(yes: int, no: int, eligible: int, threshold_pct: int = 50, closed: bool = False) -> str:
    """Decide a proposal.

    A proposal passes when YES votes are MORE than `threshold_pct` percent of ALL eligible
    members (not just of those who voted), so silence never approves spending.
    While voting is open the result is 'open' unless it is already mathematically decided.
    """
    if eligible <= 0:
        return "rejected" if closed else "open"
    passes = lambda y: y * 100 > threshold_pct * eligible  # noqa: E731
    if passes(yes):
        return "approved"
    undecided = eligible - yes - no
    if not passes(yes + max(undecided, 0)):
        return "rejected"  # cannot pass even if everyone left votes yes
    return "rejected" if closed else "open"


# --------------------------------------------------------------------------
# Profit distribution (Phase 5)
# --------------------------------------------------------------------------

def split_amount(total: Decimal, weights: dict) -> dict:
    """Split `total` in proportion to `weights`, to the paisa, with shares summing exactly to total.

    Uses the largest-remainder method so no paisa is lost or invented by rounding.
    """
    total = money(total)
    weights = {k: Decimal(str(w)) for k, w in weights.items() if Decimal(str(w)) > 0}
    if total <= ZERO or not weights:
        return {}
    weight_sum = sum(weights.values())
    paisa = int(total * 100)
    raw = {k: Decimal(paisa) * w / weight_sum for k, w in weights.items()}
    base = {k: int(v) for k, v in raw.items()}  # floor (all positive)
    left = paisa - sum(base.values())
    for k in sorted(raw, key=lambda k: (raw[k] - base[k], str(k)), reverse=True)[:left]:
        base[k] += 1
    return {k: (Decimal(v) / 100).quantize(TWO_PLACES) for k, v in base.items()}


def investment_position(invested: Decimal, capital_returned: Decimal, profit_received: Decimal,
                        distributed: Decimal) -> dict:
    """Cash view of one investment from the group's side."""
    invested, capital_returned = money(invested), money(capital_returned)
    profit_received, distributed = money(profit_received), money(distributed)
    return {
        "invested": invested,
        "capital_returned": capital_returned,
        "capital_outstanding": money(invested - capital_returned),
        "profit_received": profit_received,
        "distributed": distributed,
        "net_cash": money(capital_returned + profit_received - invested),
        "undistributed_profit": money(profit_received - distributed),
    }


# --------------------------------------------------------------------------
# Monthly collection window (accountant)
# --------------------------------------------------------------------------

def collection_window(on: date, start_day: int = 15, end_day: int = 30) -> dict:
    """The days of the month when money received may be recorded by the accountant.

    The end day is capped at the month's last day (so February's window ends on the 28th/29th).
    """
    import calendar
    last = calendar.monthrange(on.year, on.month)[1]
    start = date(on.year, on.month, min(start_day, last))
    end = date(on.year, on.month, min(end_day, last))
    is_open = start <= on <= end
    if on < start:
        next_open = start
    elif is_open:
        next_open = start
    else:
        nxt = add_months(date(on.year, on.month, 1), 1)
        next_open = date(nxt.year, nxt.month, min(start_day, calendar.monthrange(nxt.year, nxt.month)[1]))
    return {
        "open": is_open, "start": start, "end": end, "start_day": start_day, "end_day": end_day,
        "days_left": (end - on).days + 1 if is_open else 0, "next_open": next_open,
    }
