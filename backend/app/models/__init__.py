"""Database models.

Phase 1-4 tables: users, members, invitations, contribution_rules,
contribution_dues, payment_submissions, payment_allocations,
transactions (immutable ledger), expenses, audit_logs.

Phase 5-6 tables (investments, proposals, votes, documents, meetings)
are added in later phases.
"""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, event

from ..extensions import db

MONEY = db.Numeric(14, 2)

ROLES = ("super_admin", "admin", "treasurer", "accountant", "member")
PAYMENT_METHODS = ("cash", "bkash", "nagad", "bank_transfer", "other")
FUND_ACCOUNTS = ("cash", "bank", "bkash", "nagad", "other")
METHOD_TO_ACCOUNT = {"cash": "cash", "bkash": "bkash", "nagad": "nagad", "bank_transfer": "bank", "other": "other"}
TXN_TYPES = (
    "contribution", "expense", "deposit", "withdrawal", "transfer",
    "investment_out", "investment_return", "adjustment", "reversal",
)
EXPENSE_CATEGORIES = ("bank_charges", "administration", "meeting", "legal", "technology", "other")


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="member")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"), unique=True)
    failed_logins = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime(timezone=True))
    password_changed_at = db.Column(db.DateTime(timezone=True))  # sessions older than this are signed out
    last_login_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    member = db.relationship("Member", back_populates="user")

    __table_args__ = (CheckConstraint(f"role IN {ROLES}", name="ck_users_role"),)


class Member(db.Model):
    __tablename__ = "members"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30))
    email = db.Column(db.String(255))
    address = db.Column(db.String(255))
    joined_on = db.Column(db.Date, nullable=False)
    is_founding = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(20), nullable=False, default="active")  # active | inactive
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="member", uselist=False)
    dues = db.relationship("ContributionDue", back_populates="member", order_by="ContributionDue.period")


class Invitation(db.Model):
    __tablename__ = "invitations"
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="member")
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used_at = db.Column(db.DateTime(timezone=True))
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    member = db.relationship("Member")


class ContributionRule(db.Model):
    __tablename__ = "contribution_rules"
    id = db.Column(db.Integer, primary_key=True)
    effective_from = db.Column(db.Date, unique=True, nullable=False)  # first day of a month
    normal_amount = db.Column(MONEY, nullable=False)
    booster_amount = db.Column(MONEY, nullable=False)
    booster_months = db.Column(db.String(40), nullable=False, default="6,11")
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class ContributionDue(db.Model):
    __tablename__ = "contribution_dues"
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=False)
    period = db.Column(db.Date, nullable=False)  # first day of the month owed
    amount_due = db.Column(MONEY, nullable=False)
    kind = db.Column(db.String(10), nullable=False)  # normal | booster
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    member = db.relationship("Member", back_populates="dues")
    allocations = db.relationship("PaymentAllocation", back_populates="due")

    __table_args__ = (UniqueConstraint("member_id", "period", name="uq_due_member_period"),)


class PaymentSubmission(db.Model):
    __tablename__ = "payment_submissions"
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=False, index=True)
    amount = db.Column(MONEY, nullable=False)
    paid_on = db.Column(db.Date, nullable=False)
    for_period = db.Column(db.Date)  # the month this payment is for, when the accountant picked one
    method = db.Column(db.String(20), nullable=False)
    reference = db.Column(db.String(100))  # bKash/Nagad TrxID, bank reference
    receipt_url = db.Column(db.String(500))
    receipt_document_id = db.Column(db.Integer, db.ForeignKey("documents.id"))  # photo / screenshot
    note = db.Column(db.Text)
    status = db.Column(db.String(12), nullable=False, default="pending")  # pending|verified|rejected|reversed
    submitted_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    verified_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    verified_at = db.Column(db.DateTime(timezone=True))
    rejection_reason = db.Column(db.Text)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id"))
    edited_at = db.Column(db.DateTime(timezone=True))
    edited_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    member = db.relationship("Member")
    submitted_by = db.relationship("User", foreign_keys=[submitted_by_id])
    verified_by = db.relationship("User", foreign_keys=[verified_by_id])
    edited_by = db.relationship("User", foreign_keys=[edited_by_id])
    allocations = db.relationship("PaymentAllocation", back_populates="submission", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payment_positive"),
        CheckConstraint(f"method IN {PAYMENT_METHODS}", name="ck_payment_method"),
    )


class PaymentAllocation(db.Model):
    """How much of a verified payment covers which month's due."""
    __tablename__ = "payment_allocations"
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("payment_submissions.id"), nullable=False, index=True)
    due_id = db.Column(db.Integer, db.ForeignKey("contribution_dues.id"), nullable=False, index=True)
    amount = db.Column(MONEY, nullable=False)

    submission = db.relationship("PaymentSubmission", back_populates="allocations")
    due = db.relationship("ContributionDue", back_populates="allocations")


class Transaction(db.Model):
    """The financial ledger. Rows are never updated or deleted; mistakes are fixed with reversals."""
    __tablename__ = "transactions"
    id = db.Column(db.Integer, primary_key=True)
    txn_date = db.Column(db.Date, nullable=False, index=True)
    txn_type = db.Column(db.String(20), nullable=False)
    direction = db.Column(db.String(3), nullable=False)  # in | out
    account = db.Column(db.String(10), nullable=False, default="cash")
    amount = db.Column(MONEY, nullable=False)
    description = db.Column(db.String(500), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"))
    reverses_id = db.Column(db.Integer, db.ForeignKey("transactions.id"), unique=True)
    related_id = db.Column(db.Integer, db.ForeignKey("transactions.id"))  # other leg of a transfer
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    member = db.relationship("Member")
    created_by = db.relationship("User")

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_txn_positive"),
        CheckConstraint("direction IN ('in', 'out')", name="ck_txn_direction"),
        CheckConstraint(f"txn_type IN {TXN_TYPES}", name="ck_txn_type"),
        CheckConstraint(f"account IN {FUND_ACCOUNTS}", name="ck_txn_account"),
    )

    @property
    def reference(self) -> str:
        """Derived from the permanent id, so it never needs an UPDATE."""
        return f"TXN-{self.txn_date.year}-{self.id:06d}" if self.id else ""


class Expense(db.Model):
    __tablename__ = "expenses"
    id = db.Column(db.Integer, primary_key=True)
    expense_date = db.Column(db.Date, nullable=False)
    category = db.Column(db.String(30), nullable=False)
    amount = db.Column(MONEY, nullable=False)
    description = db.Column(db.String(500), nullable=False)
    paid_from = db.Column(db.String(10), nullable=False, default="cash")
    receipt_url = db.Column(db.String(500))
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id"), nullable=False)
    voided = db.Column(db.Boolean, nullable=False, default=False)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    transaction = db.relationship("Transaction")

    __table_args__ = (CheckConstraint("amount > 0", name="ck_expense_positive"),)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(60), nullable=False, index=True)
    entity = db.Column(db.String(40))
    entity_id = db.Column(db.Integer)
    details = db.Column(db.JSON)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = db.relationship("User")


# ---------------------------------------------------------------- Phase 5

PROPOSAL_KINDS = ("investment", "general")
VOTE_CHOICES = ("yes", "no", "abstain")
POLICIES = ("equal", "contribution", "reinvest", "custom")
INV_KINDS = ("capital_invested", "capital_returned", "profit_received", "profit_distributed",
             "business_income", "business_expense", "loss")


class Proposal(db.Model):
    __tablename__ = "proposals"
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(12), nullable=False, default="investment")
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    business_name = db.Column(db.String(200))
    amount_requested = db.Column(MONEY)
    distribution_policy = db.Column(db.String(12))  # for investment proposals
    policy_notes = db.Column(db.Text)
    document_url = db.Column(db.String(500))
    threshold_pct = db.Column(db.Integer, nullable=False, default=50)
    voting_deadline = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(12), nullable=False, default="open")  # open|approved|rejected|withdrawn
    eligible_count = db.Column(db.Integer)  # snapshot when decided
    decided_at = db.Column(db.DateTime(timezone=True))
    proposed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    proposed_by = db.relationship("User")
    votes = db.relationship("Vote", back_populates="proposal", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("threshold_pct BETWEEN 1 AND 99", name="ck_proposal_threshold"),
    )


class Vote(db.Model):
    __tablename__ = "votes"
    id = db.Column(db.Integer, primary_key=True)
    proposal_id = db.Column(db.Integer, db.ForeignKey("proposals.id"), nullable=False, index=True)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=False)
    choice = db.Column(db.String(8), nullable=False)
    comment = db.Column(db.String(500))
    voted_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    proposal = db.relationship("Proposal", back_populates="votes")
    member = db.relationship("Member")

    __table_args__ = (UniqueConstraint("proposal_id", "member_id", name="uq_vote_once"),)


class Investment(db.Model):
    __tablename__ = "investments"
    id = db.Column(db.Integer, primary_key=True)
    proposal_id = db.Column(db.Integer, db.ForeignKey("proposals.id"), unique=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    partners = db.Column(db.Text)  # other owners / operating partners
    group_ownership_pct = db.Column(db.Numeric(5, 2))
    agreement_url = db.Column(db.String(500))
    start_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(10), nullable=False, default="active")  # active|closed
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    proposal = db.relationship("Proposal")
    policies = db.relationship("InvestmentPolicy", back_populates="investment",
                               order_by="InvestmentPolicy.id")
    entries = db.relationship("InvestmentTransaction", back_populates="investment",
                              order_by="InvestmentTransaction.txn_date")


class InvestmentPolicy(db.Model):
    """Profit-distribution agreement. Never edited: a change adds a new row (needs an approved proposal)."""
    __tablename__ = "investment_policies"
    id = db.Column(db.Integer, primary_key=True)
    investment_id = db.Column(db.Integer, db.ForeignKey("investments.id"), nullable=False, index=True)
    policy = db.Column(db.String(12), nullable=False)
    notes = db.Column(db.Text)
    effective_from = db.Column(db.Date, nullable=False)
    proposal_id = db.Column(db.Integer, db.ForeignKey("proposals.id"))
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    investment = db.relationship("Investment", back_populates="policies")


class InvestmentTransaction(db.Model):
    __tablename__ = "investment_transactions"
    id = db.Column(db.Integer, primary_key=True)
    investment_id = db.Column(db.Integer, db.ForeignKey("investments.id"), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)
    amount = db.Column(MONEY, nullable=False)
    txn_date = db.Column(db.Date, nullable=False)
    description = db.Column(db.String(500))
    document_url = db.Column(db.String(500))
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id"))  # ledger link for cash movements
    voided = db.Column(db.Boolean, nullable=False, default=False)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    investment = db.relationship("Investment", back_populates="entries")
    shares = db.relationship("DistributionShare", back_populates="entry")

    __table_args__ = (CheckConstraint("amount > 0", name="ck_invtxn_positive"),)


class DistributionShare(db.Model):
    """One member's part of a profit distribution, each with its own ledger entry."""
    __tablename__ = "distribution_shares"
    id = db.Column(db.Integer, primary_key=True)
    entry_id = db.Column(db.Integer, db.ForeignKey("investment_transactions.id"), nullable=False, index=True)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=False)
    amount = db.Column(MONEY, nullable=False)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id"), nullable=False)

    entry = db.relationship("InvestmentTransaction", back_populates="shares")
    member = db.relationship("Member")


# ---------------------------------------------------------------- Phase 6

DOC_CATEGORIES = ("group_agreements", "member_records", "payment_receipts", "bank_statements",
                  "financial_reports", "business_agreements", "investment_proposals", "meeting_minutes", "other")
DOC_VISIBILITY = ("members", "finance")  # finance = treasurer, super admin and the uploader only


class Document(db.Model):
    """Document metadata. The file itself is either uploaded (DocumentFile) or a Google Drive / web link."""
    __tablename__ = "documents"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(30), nullable=False)
    description = db.Column(db.Text)
    visibility = db.Column(db.String(10), nullable=False, default="members")
    source = db.Column(db.String(10), nullable=False)  # upload | link
    url = db.Column(db.String(1000))  # for links (Google Drive etc.)
    filename = db.Column(db.String(255))
    content_type = db.Column(db.String(100))
    size_bytes = db.Column(db.Integer)
    sha256 = db.Column(db.String(64), index=True)
    document_date = db.Column(db.Date)
    folder = db.Column(db.String(300), index=True)  # e.g. "Bank statements/2025" (kept from Google Drive)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"))
    investment_id = db.Column(db.Integer, db.ForeignKey("investments.id"))
    meeting_id = db.Column(db.Integer, db.ForeignKey("meetings.id"))
    archived = db.Column(db.Boolean, nullable=False, default=False)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    uploaded_by = db.relationship("User")
    member = db.relationship("Member")
    investment = db.relationship("Investment")
    meeting = db.relationship("Meeting", back_populates="documents")


class DocumentFile(db.Model):
    """File bytes kept in the database (Render's disk is wiped on every deploy). Loaded only on download."""
    __tablename__ = "document_files"
    document_id = db.Column(db.Integer, db.ForeignKey("documents.id"), primary_key=True)
    data = db.Column(db.LargeBinary, nullable=False)
    thumb = db.Column(db.LargeBinary)  # small JPEG preview for images


class DocumentFolder(db.Model):
    """A folder in the Document Center, e.g. one per member. `name` is the full path ("Kazi Islam/2025")."""
    __tablename__ = "document_folders"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(300), unique=True, nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"))
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    member = db.relationship("Member")


class Meeting(db.Model):
    __tablename__ = "meetings"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    scheduled_at = db.Column(db.DateTime(timezone=True), nullable=False)
    location = db.Column(db.String(300))  # place or online meeting link
    agenda = db.Column(db.Text)
    status = db.Column(db.String(10), nullable=False, default="scheduled")  # scheduled|held|cancelled
    minutes = db.Column(db.Text)
    decisions = db.Column(db.Text)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    attendance = db.relationship("MeetingAttendance", back_populates="meeting", cascade="all, delete-orphan")
    documents = db.relationship("Document", back_populates="meeting")


class MeetingAttendance(db.Model):
    __tablename__ = "meeting_attendance"
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey("meetings.id"), nullable=False, index=True)
    member_id = db.Column(db.Integer, db.ForeignKey("members.id"), nullable=False)
    status = db.Column(db.String(10), nullable=False)  # present|absent|excused

    meeting = db.relationship("Meeting", back_populates="attendance")
    member = db.relationship("Member")

    __table_args__ = (UniqueConstraint("meeting_id", "member_id", name="uq_attendance_once"),)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(30), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text)
    link = db.Column(db.String(300))
    read_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)


class Setting(db.Model):
    """Small group-wide settings an Admin can change on the site (e.g. the shared Google Drive folder)."""
    __tablename__ = "settings"
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.Text)
    updated_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


Index("ix_txn_type_date", Transaction.txn_type, Transaction.txn_date)


# ---- Application-level immutability (Postgres also gets a trigger, see cli.py) ----

class ImmutableRecordError(RuntimeError):
    pass


def _block(mapper, connection, target):
    raise ImmutableRecordError(f"{target.__tablename__} rows are permanent; record a reversal instead")


def _block_update(mapper, connection, target):
    session = db.object_session(target)
    if session is None or session.is_modified(target, include_collections=False):
        _block(mapper, connection, target)


event.listen(Transaction, "before_update", _block_update)
event.listen(Transaction, "before_delete", _block)
event.listen(AuditLog, "before_update", _block_update)
event.listen(AuditLog, "before_delete", _block)
