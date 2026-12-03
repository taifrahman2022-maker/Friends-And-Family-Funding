# Friends And Family Funding (FAFF)

A website to manage financial calculation and investment of funding.

Private web platform for a 10-member group that contributes **৳1,000 a month**, rising to **৳2,000 in May and November** (the booster replaces the normal payment). That is ৳14,000 per member and ৳140,000 for the group each year.

Stack: React + Vite + Tailwind · Flask + SQLAlchemy + Marshmallow · PostgreSQL · Chart.js · ReportLab / OpenPyXL · Render.

## What is built (Phases 1–4)

| Area | Status |
|---|---|
| Login, roles (Super Admin / Treasurer / Member), account lockout after 5 failed attempts | ✅ |
| Member profiles; accounts created manually **or** by one-time invitation link | ✅ |
| Automatic monthly dues and May/November boosters, from each member's join month | ✅ |
| Contribution rules that can change from a future month without touching past dues | ✅ |
| Payment submission (cash, bKash, Nagad, bank transfer, other) → treasurer verification | ✅ |
| Partial payments (applied oldest month first) and advance payments (held as credit, applied automatically) | ✅ |
| Duplicate prevention (same transaction ID, or same member/amount/date/method) | ✅ |
| Immutable ledger with `TXN-YYYY-NNNNNN` references; corrections only by reversal | ✅ |
| Expenses, deposits, withdrawals, adjustments, transfers between cash/bank/bKash/Nagad | ✅ |
| Dashboard: available cash, collected vs expected, outstanding, pending, chart | ✅ |
| Monthly and annual statements, PDF and Excel export | ✅ |
| Audit trail of every important action | ✅ |
| Phase 5 Investments, proposals, voting · Phase 6 Documents/Google Drive, meetings, notifications | ⏳ next |

### Money rules the code enforces
- Only **verified** payments count as collected money or reach the ledger.
- A treasurer cannot verify a payment for their own member account.
- Amounts are stored as `NUMERIC(14,2)` and handled as `Decimal`; the API sends money as strings, never floats.
- Ledger and audit rows cannot be edited or deleted — blocked in the app *and* by a PostgreSQL trigger. A mistake is fixed by posting a reversal with a written reason, so the history shows both.
- Contributions can only be reversed from the Payments page, so member balances and the ledger stay in step.

## Run it locally

You need Python 3.11+, Node 18+ and PostgreSQL.

```bash
# 1. Database
createuser faff --pwprompt          # password: faff (or change DATABASE_URL)
createdb faff --owner faff

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env                               # then edit SECRET_KEY and CONTRIBUTION_START
flask --app wsgi setup                                # creates tables, ledger protection, rule, first Super Admin
flask --app wsgi run --debug                          # http://localhost:5000

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev                                           # http://localhost:5173
```

Log in as the Super Admin, then add the other nine members from **Members → Add member**.

**Set `CONTRIBUTION_START` before running setup** to the first month your group actually owed money. Dues are generated from that month (or from a member's join date if later).

### Bringing in past records
Before going live, enter historical payments as verified payments with their real dates (Payments → Record payment → tick "verify now"), and any opening cash balance as a Ledger → Adjustment. Then compare the Members page against your existing spreadsheet line by line.

## Tests

```bash
cd backend && pytest          # money logic, exports, and full API workflow (SQLite in memory)
cd frontend && npm test       # formatting helpers
```

## Deploy on Render

1. Push this repository to a **private** GitHub repo (this repository).
2. In Render: **New → Blueprint**, pick the repo. `render.yaml` creates the database, API and website.
3. Set `FRONTEND_URL` and `CORS_ORIGINS` on **faff-api** to the faff-web URL, and `VITE_API_URL` on **faff-web** to the faff-api URL. Redeploy both.
4. Run the one-time setup against the Render database from your computer:
   `DATABASE_URL="<Render external connection string>" SECRET_KEY="<the value Render generated>" flask --app wsgi setup`
5. Turn on database backups in Render and download one monthly.

Use a paid database plan for real money records; free databases expire.

## Before using it for real money
Test the calculations against your existing records, try each role's permissions with a test account, confirm a backup restores, and only then switch over. Keep the old spreadsheet in parallel for the first two months.

See `docs/` for requirements, database design, API reference and a user manual.
