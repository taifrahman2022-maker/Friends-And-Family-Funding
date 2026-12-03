"""Input validation (Marshmallow). Output is built with plain dicts in serializers.py."""
from decimal import Decimal

from marshmallow import Schema, ValidationError, fields, validate, validates, validates_schema

from .models import EXPENSE_CATEGORIES, FUND_ACCOUNTS, PAYMENT_METHODS, ROLES

Money = lambda **kw: fields.Decimal(places=2, as_string=True, validate=validate.Range(min=Decimal("0.01"), max=Decimal("10000000")), **kw)  # noqa: E731


class StrictSchema(Schema):
    class Meta:
        # Reject unexpected fields instead of silently ignoring them
        unknown = "raise"


class LoginSchema(StrictSchema):
    email = fields.Email(required=True)
    password = fields.String(required=True, validate=validate.Length(min=1, max=200))


def _password():
    return fields.String(required=True, validate=validate.Length(min=10, max=200,
                         error="Password must be at least 10 characters"))


class ChangePasswordSchema(StrictSchema):
    current_password = fields.String(required=True)
    new_password = _password()


class AcceptInviteSchema(StrictSchema):
    token = fields.String(required=True)
    password = _password()


class MemberCreateSchema(StrictSchema):
    full_name = fields.String(required=True, validate=validate.Length(min=2, max=120))
    phone = fields.String(load_default=None, validate=validate.Length(max=30))
    email = fields.Email(load_default=None)
    address = fields.String(load_default=None, validate=validate.Length(max=255))
    joined_on = fields.Date(required=True)
    is_founding = fields.Boolean(load_default=False)
    notes = fields.String(load_default=None)
    # Account creation, method 1: Super Admin sets an initial password now
    create_login = fields.Boolean(load_default=False)
    role = fields.String(load_default="member", validate=validate.OneOf(ROLES))
    initial_password = fields.String(load_default=None, validate=validate.Length(min=10, max=200))

    @validates_schema
    def _login_fields(self, data, **kwargs):
        if data.get("create_login"):
            if not data.get("email"):
                raise ValidationError("Email is required to create a login", "email")
            if not data.get("initial_password"):
                raise ValidationError("Set an initial password (10+ characters)", "initial_password")


class MemberUpdateSchema(StrictSchema):
    full_name = fields.String(validate=validate.Length(min=2, max=120))
    phone = fields.String(allow_none=True, validate=validate.Length(max=30))
    email = fields.Email(allow_none=True)
    address = fields.String(allow_none=True, validate=validate.Length(max=255))
    status = fields.String(validate=validate.OneOf(["active", "inactive"]))
    notes = fields.String(allow_none=True)


class InviteSchema(StrictSchema):
    member_id = fields.Integer(required=True)
    email = fields.Email(required=True)
    role = fields.String(load_default="member", validate=validate.OneOf(ROLES))


class UserUpdateSchema(StrictSchema):
    role = fields.String(validate=validate.OneOf(ROLES))
    is_active = fields.Boolean()
    reset_password = fields.String(validate=validate.Length(min=10, max=200))


class PaymentCreateSchema(StrictSchema):
    member_id = fields.Integer(load_default=None)  # members always submit for themselves
    amount = Money(required=True)
    paid_on = fields.Date(required=True)
    method = fields.String(required=True, validate=validate.OneOf(PAYMENT_METHODS))
    reference = fields.String(load_default=None, validate=validate.Length(max=100))
    receipt_url = fields.Url(load_default=None, require_tld=False)
    note = fields.String(load_default=None, validate=validate.Length(max=1000))
    confirm_duplicate = fields.Boolean(load_default=False)
    verify_now = fields.Boolean(load_default=False)  # treasurer manual entry
    account = fields.String(load_default=None, validate=validate.OneOf(FUND_ACCOUNTS))

    @validates("reference")
    def _strip(self, value, **kwargs):
        if value is not None and not value.strip():
            raise ValidationError("Reference cannot be blank")


class VerifySchema(StrictSchema):
    account = fields.String(load_default=None, validate=validate.OneOf(FUND_ACCOUNTS))


class ReasonSchema(StrictSchema):
    reason = fields.String(required=True, validate=validate.Length(min=5, max=500))


class ExpenseCreateSchema(StrictSchema):
    expense_date = fields.Date(required=True)
    category = fields.String(required=True, validate=validate.OneOf(EXPENSE_CATEGORIES))
    amount = Money(required=True)
    description = fields.String(required=True, validate=validate.Length(min=3, max=500))
    paid_from = fields.String(load_default="cash", validate=validate.OneOf(FUND_ACCOUNTS))
    receipt_url = fields.Url(load_default=None, require_tld=False)


class LedgerEntrySchema(StrictSchema):
    """Manual deposits (e.g. bank interest), withdrawals and adjustments."""
    txn_type = fields.String(required=True, validate=validate.OneOf(["deposit", "withdrawal", "adjustment"]))
    direction = fields.String(load_default=None, validate=validate.OneOf(["in", "out"]))
    amount = Money(required=True)
    txn_date = fields.Date(required=True)
    account = fields.String(required=True, validate=validate.OneOf(FUND_ACCOUNTS))
    description = fields.String(required=True, validate=validate.Length(min=3, max=500))

    @validates_schema
    def _direction(self, data, **kwargs):
        if data["txn_type"] == "adjustment" and not data.get("direction"):
            raise ValidationError("Choose whether the adjustment adds or removes money", "direction")


class TransferSchema(StrictSchema):
    from_account = fields.String(required=True, validate=validate.OneOf(FUND_ACCOUNTS))
    to_account = fields.String(required=True, validate=validate.OneOf(FUND_ACCOUNTS))
    amount = Money(required=True)
    txn_date = fields.Date(required=True)
    description = fields.String(load_default="Transfer between group accounts", validate=validate.Length(max=500))

    @validates_schema
    def _different(self, data, **kwargs):
        if data["from_account"] == data["to_account"]:
            raise ValidationError("Choose two different accounts", "to_account")


class RuleSchema(StrictSchema):
    effective_from = fields.Date(required=True)
    normal_amount = Money(required=True)
    booster_amount = Money(required=True)
    booster_months = fields.List(fields.Integer(validate=validate.Range(1, 12)), load_default=[5, 11])
    notes = fields.String(load_default=None)

    @validates("effective_from")
    def _first_of_month(self, value, **kwargs):
        if value.day != 1:
            raise ValidationError("Rules start on the first day of a month")


class GenerateDuesSchema(StrictSchema):
    through = fields.String(required=True, validate=validate.Regexp(r"^\d{4}-\d{2}$", error="Use YYYY-MM"))
