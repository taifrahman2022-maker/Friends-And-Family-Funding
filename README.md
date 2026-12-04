# Friends And Family Funding (FAFF)

**Live website:** https://faff-web.onrender.com

**API:** https://faff-api-sg.onrender.com


A website to manage financial calculation and investment of funding.

Private web platform for a 10-member group that contributes **৳1,000 a month**, rising to **৳2,000 in June and November** (the booster replaces the normal payment). That is ৳14,000 per member and ৳140,000 for the group each year.

Stack: React + Vite + Tailwind · Flask + SQLAlchemy + Marshmallow · PostgreSQL · Chart.js · ReportLab / OpenPyXL · Render.

## What is built (Phases 1–6)

| Area | Status |
|---|---|
| Login, roles (Super Admin / Admin / Treasurer / Accountant / Member), account lockout after 5 failed attempts | ✅ |
| Accountant records money received only from the 15th to the 30th (month end in short months); one accountant at a time | ✅ |
| "This month" collection list, fresh every month; yearly members × months summary; automatic reminder when the window opens | ✅ |
| Member profiles; accounts created manually **or** by one-time invitation link | ✅ |
| Automatic monthly dues and June/November boosters, from each member's join month | ✅ |
| Contribution rules that can change from a future month without touching past dues | ✅ |
| The accountant records money received by bKash, Nagad or hand cash, with a photo or screenshot as proof; members see their status and get a notification | ✅ |
| Partial payments (applied oldest month first) and advance payments (held as credit, applied automatically) | ✅ |
| Duplicate prevention (same transaction ID, or same member/amount/date/method) | ✅ |
| Immutable ledger with `TXN-YYYY-NNNNNN` references; corrections only by reversal | ✅ |
| Expenses, deposits, withdrawals, adjustments, transfers between cash/bank/bKash/Nagad | ✅ |
| Dashboard: available cash, collected vs expected, outstanding, pending, chart | ✅ |
| Monthly and annual statements, PDF and Excel export | ✅ |
| Audit trail of every important action | ✅ |
| Proposals and voting: one vote per active member; passes only with a majority of ALL active members (or a higher threshold) | ✅ |
| Investments from approved proposals: capital out/in, profit received, business income/expenses, approved-amount limit | ✅ |
| Profit distribution by the voted policy (equal, by contributions, reinvest, custom), paid to each member through the ledger | ✅ |
| Document Center: file uploads (≤5 MB, stored in the database, login required) and Google Drive links; treasurer-only visibility; archive instead of delete | ✅ |
| Meetings: schedule, agenda, attendance, minutes and decisions, linked documents | ✅ |
| Notifications: payment submitted/verified/rejected, votes, results, meetings, profit shares, dues and booster reminders; optional email | ✅ |
| Bulk import of past payments from CSV (preview, all-or-nothing, safe to repeat) | ✅ |
| Full backup download (every table as one Excel file, no passwords) | ✅ |
| Automatic tests on every push (GitHub Actions: SQLite + PostgreSQL, website build) | ✅ |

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
Use **Payments → Import past payments**: download the template, fill one row per payment (member, amount, date, method, reference), and Preview. Nothing is saved if any row has an error, and rows already recorded are skipped, so re-importing the same file is safe. Record any opening cash balance as a Ledger → Adjustment, then compare the Members page with your old spreadsheet.

### Backups
Neon keeps its own restore history. In addition, download **Admin → Download full backup** once a month and keep it somewhere private.

## Tests

```bash
cd backend && pytest          # money logic, exports, and full API workflow (SQLite in memory)
cd frontend && npm test       # formatting helpers
```

## Deploy (Render + Neon)

1. **Neon:** create a project (region close to Bangladesh, e.g. Singapore). Copy the **pooled** connection string from *Connect*.
2. **Render:** *New → Blueprint*, pick this repo and branch `main`. The website address and API address are already set in `render.yaml` (`faff-web` and `faff-api-sg`, Singapore region).
3. In **faff-api-sg → Environment**, add `DATABASE_URL` (the Neon string) and, for a new database, `ADMIN_EMAIL`, `ADMIN_NAME`, `ADMIN_PASSWORD` (10+ characters). Save, which redeploys. If Render gave either service a different address, update `FRONTEND_URL`/`CORS_ORIGINS` and `VITE_API_URL` in `render.yaml`.
4. Open the website, log in as the Super Admin, then **delete `ADMIN_PASSWORD`** from faff-api-sg's environment settings.

On every start the API runs `flask --app wsgi bootstrap`, which creates the tables, the ledger protection trigger and the default contribution rule. It creates the Super Admin only once. Free Render services sleep when idle, so the first visit after a quiet period takes about a minute.

## Optional: email notifications
Notifications always appear in the app. To also send email, add these to faff-api-sg's environment on Render:
`SMTP_HOST`, `SMTP_PORT` (587), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`. For Gmail, use an App Password, not your normal password.

## Before using it for real money
Test the calculations against your existing records, try each role's permissions with a test account, confirm a backup restores, and only then switch over. Keep the old spreadsheet in parallel for the first two months.

See `docs/` for requirements, database design, API reference and a user manual.
