"""Command-line setup:  flask --app wsgi setup  |  flask --app wsgi generate-dues 2026-12"""
from decimal import Decimal
import getpass
import os

import click
from flask import current_app
from sqlalchemy import text
from werkzeug.security import generate_password_hash

from .extensions import db
from .models import ContributionRule, Member, User
from .services.contributions import generate_dues
from .utils.audit import audit
from .utils.dates import current_month, parse_month

# Postgres-level guard: even direct SQL cannot change or delete ledger and audit rows.
PROTECT_SQL = """
CREATE OR REPLACE FUNCTION faff_block_changes() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION '% rows are permanent. Record a reversal instead.', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS transactions_immutable ON transactions;
CREATE TRIGGER transactions_immutable BEFORE UPDATE OR DELETE ON transactions
  FOR EACH ROW EXECUTE FUNCTION faff_block_changes();
DROP TRIGGER IF EXISTS audit_logs_immutable ON audit_logs;
CREATE TRIGGER audit_logs_immutable BEFORE UPDATE OR DELETE ON audit_logs
  FOR EACH ROW EXECUTE FUNCTION faff_block_changes();
"""


def protect_ledger():
    if db.engine.dialect.name == "postgresql":
        with db.engine.begin() as conn:
            conn.execute(text(PROTECT_SQL))


def migrate_schema():
    """Small in-place changes for databases created by an earlier version (Postgres only; idempotent)."""
    if db.engine.dialect.name != "postgresql":
        return
    from .models import ROLES
    roles = ", ".join(f"'{r}'" for r in ROLES)
    with db.engine.begin() as conn:
        conn.execute(text("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_role"))
        conn.execute(text(f"ALTER TABLE users ADD CONSTRAINT ck_users_role CHECK (role IN ({roles}))"))
        conn.execute(text("ALTER TABLE payment_submissions ADD COLUMN IF NOT EXISTS receipt_document_id "
                          "INTEGER REFERENCES documents(id)"))
        conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS folder VARCHAR(300)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_documents_folder ON documents (folder)"))
        conn.execute(text("ALTER TABLE document_files ADD COLUMN IF NOT EXISTS thumb BYTEA"))
        conn.execute(text("ALTER TABLE payment_submissions ADD COLUMN IF NOT EXISTS edited_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE payment_submissions ADD COLUMN IF NOT EXISTS for_period DATE"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE payment_submissions ADD COLUMN IF NOT EXISTS edited_by_id INTEGER REFERENCES users(id)"))


def ensure_default_rule():
    if ContributionRule.query.count() == 0:
        cfg = current_app.config
        db.session.add(ContributionRule(
            effective_from=cfg["CONTRIBUTION_START"].replace(day=1),
            normal_amount=Decimal(cfg["NORMAL_AMOUNT"]), booster_amount=Decimal(cfg["BOOSTER_AMOUNT"]),
            booster_months=cfg["BOOSTER_MONTHS"], notes="Founding rule: 1,000 monthly, 2,000 in June and November",
        ))


def create_first_admin(email: str, name: str, password: str, joined: str | None):
    from datetime import date
    member = Member(full_name=name, email=email.lower(), is_founding=True,
                    joined_on=date.fromisoformat(joined) if joined else current_app.config["CONTRIBUTION_START"])
    db.session.add(member)
    db.session.flush()
    user = User(email=email.lower(), role="super_admin", member_id=member.id,
                password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.flush()
    audit("setup_completed", "user", user.id, user_id=user.id)
    db.session.commit()


def sync_founding_rule():
    """If the group corrects its booster months (BOOSTER_MONTHS), update the founding rule and the dues
    already created from it. Only when there is a single rule, so later rule changes are never rewritten."""
    rules = ContributionRule.query.all()
    want = ",".join(str(int(m)) for m in sorted(int(x) for x in current_app.config["BOOSTER_MONTHS"].split(",") if x.strip()))
    if len(rules) != 1 or rules[0].booster_months == want:
        return []
    from .services.contributions import recompute_dues
    old = rules[0].booster_months
    rules[0].booster_months = want
    rules[0].notes = (rules[0].notes or "").replace("May and November", "June and November")
    db.session.flush()
    touched = recompute_dues()
    audit("booster_months_changed", "contribution_rule", rules[0].id, user_id="system", before=old, after=want,
          members_recalculated=len(touched))
    return touched


def register_cli(app):
    @app.cli.command("setup")
    @click.option("--admin-email", prompt="Super Admin email")
    @click.option("--admin-name", prompt="Super Admin full name (also a member)")
    @click.option("--joined", default=None, help="Date the admin joined, YYYY-MM-DD (default: contribution start)")
    def setup(admin_email, admin_name, joined):
        """Create tables, protect the ledger, add the default contribution rule and the first Super Admin."""
        db.create_all()
        migrate_schema()
        protect_ledger()
        ensure_default_rule()
        if User.query.filter_by(role="super_admin").first():
            db.session.commit()
            click.echo("A Super Admin already exists; tables and rules are up to date.")
            return
        password = getpass.getpass("Super Admin password (10+ characters): ")
        if len(password) < 10 or password != getpass.getpass("Repeat password: "):
            raise click.ClickException("Passwords must match and be at least 10 characters")
        create_first_admin(admin_email, admin_name, password, joined)
        click.echo(f"Ready. Log in as {admin_email} and add the other members from the Members page.")

    @app.cli.command("bootstrap")
    def bootstrap():
        """Non-interactive setup for hosting (runs before every start; safe to repeat).

        Creates tables, ledger protection and the default rule. The first time, it also creates
        the Super Admin from ADMIN_EMAIL, ADMIN_NAME and ADMIN_PASSWORD. Remove ADMIN_PASSWORD
        from the host's settings after the first successful login.
        """
        db.create_all()
        migrate_schema()
        protect_ledger()
        ensure_default_rule()
        db.session.commit()
        changed = sync_founding_rule()
        db.session.commit()
        if changed:
            click.echo(f"bootstrap: booster months updated, dues recalculated for {len(changed)} members")
        if User.query.filter_by(role="super_admin").first():
            click.echo("bootstrap: database ready")
            return
        email, name, password = (os.environ.get(k, "").strip() for k in ("ADMIN_EMAIL", "ADMIN_NAME", "ADMIN_PASSWORD"))
        if not (email and name and len(password) >= 10):
            click.echo("bootstrap: no Super Admin yet. Set ADMIN_EMAIL, ADMIN_NAME and ADMIN_PASSWORD (10+ chars).")
            return
        create_first_admin(email, name, password, os.environ.get("ADMIN_JOINED") or None)
        click.echo(f"bootstrap: Super Admin {email} created")

    @app.cli.command("generate-dues")
    @click.argument("through", required=False)
    def generate_dues_cmd(through):
        """Create missing monthly dues up to THROUGH (YYYY-MM, default this month)."""
        created = generate_dues(parse_month(through) if through else current_month())
        db.session.commit()
        click.echo(f"Created {created} dues")
