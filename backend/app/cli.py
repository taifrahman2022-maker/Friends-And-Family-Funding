"""Command-line setup:  flask --app wsgi setup  |  flask --app wsgi generate-dues 2026-12"""
from decimal import Decimal
import getpass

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


def ensure_default_rule():
    if ContributionRule.query.count() == 0:
        cfg = current_app.config
        db.session.add(ContributionRule(
            effective_from=cfg["CONTRIBUTION_START"].replace(day=1),
            normal_amount=Decimal(cfg["NORMAL_AMOUNT"]), booster_amount=Decimal(cfg["BOOSTER_AMOUNT"]),
            booster_months=cfg["BOOSTER_MONTHS"], notes="Founding rule: 1,000 monthly, 2,000 in May and November",
        ))


def register_cli(app):
    @app.cli.command("setup")
    @click.option("--admin-email", prompt="Super Admin email")
    @click.option("--admin-name", prompt="Super Admin full name (also a member)")
    @click.option("--joined", default=None, help="Date the admin joined, YYYY-MM-DD (default: contribution start)")
    def setup(admin_email, admin_name, joined):
        """Create tables, protect the ledger, add the default contribution rule and the first Super Admin."""
        db.create_all()
        protect_ledger()
        ensure_default_rule()
        if User.query.filter_by(role="super_admin").first():
            db.session.commit()
            click.echo("A Super Admin already exists; tables and rules are up to date.")
            return
        password = getpass.getpass("Super Admin password (10+ characters): ")
        if len(password) < 10 or password != getpass.getpass("Repeat password: "):
            raise click.ClickException("Passwords must match and be at least 10 characters")
        from datetime import date
        member = Member(full_name=admin_name, email=admin_email.lower(), is_founding=True,
                        joined_on=date.fromisoformat(joined) if joined else current_app.config["CONTRIBUTION_START"])
        db.session.add(member)
        db.session.flush()
        user = User(email=admin_email.lower(), role="super_admin", member_id=member.id,
                    password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.flush()
        audit("setup_completed", "user", user.id, user_id=user.id)
        db.session.commit()
        click.echo(f"Ready. Log in as {admin_email} and add the other members from the Members page.")

    @app.cli.command("generate-dues")
    @click.argument("through", required=False)
    def generate_dues_cmd(through):
        """Create missing monthly dues up to THROUGH (YYYY-MM, default this month)."""
        created = generate_dues(parse_month(through) if through else current_month())
        db.session.commit()
        click.echo(f"Created {created} dues")
