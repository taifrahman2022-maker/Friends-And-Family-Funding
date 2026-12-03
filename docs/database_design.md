# Database design

All money columns are `NUMERIC(14,2)`. Times are stored with time zone.

| Table | Purpose | Key rules |
|---|---|---|
| `users` | Login accounts | unique email; role ∈ super_admin/treasurer/member; lockout fields |
| `members` | Member profiles | `joined_on` decides the first month owed; status active/inactive |
| `invitations` | One-time registration links | only a SHA-256 hash of the token is stored; expires after 7 days |
| `contribution_rules` | Normal/booster amounts from a month onward | new rules only for months with no dues yet |
| `contribution_dues` | What each member owes each month | unique (member, month) |
| `payment_submissions` | Payments members/treasurer report | status pending → verified / rejected; verified → reversed |
| `payment_allocations` | Which month a verified payment covers | rebuilt when a payment is reversed |
| `transactions` | **Immutable ledger** | no UPDATE/DELETE (app + Postgres trigger); `reverses_id` links corrections; reference `TXN-YYYY-NNNNNN` from id |
| `expenses` | Group spending | each has a ledger transaction; voided by reversing it |
| `audit_logs` | Who did what, when, from where | immutable |

| `proposals` | Group decisions put to a vote | status open → approved / rejected / withdrawn; threshold % of ALL active members |
| `votes` | One per member per proposal | unique (proposal, member); changeable while open |
| `investments` | One business, created from an approved proposal | approved amount caps capital invested |
| `investment_policies` | Profit-sharing agreement history | never edited; a change adds a row linked to an approving vote |
| `investment_transactions` | Capital, returns, profit, business results | cash kinds link to a ledger row; voided by reversal |
| `distribution_shares` | Each member's payout from a distribution | one ledger withdrawal per member |

| `documents` | Document metadata, visibility and links to member / investment / meeting | archived, never deleted; SHA-256 to catch duplicates |
| `document_files` | Uploaded file bytes (≤5 MB) | kept in Postgres because Render's disk is wiped on deploy |
| `meetings` | Schedule, agenda, minutes, decisions | status scheduled / held / cancelled |
| `meeting_attendance` | Present / absent / excused per member | unique (meeting, member) |
| `notifications` | In-app messages per user | read_at marks them read |

## Derived figures
- **Expected** = sum of dues up to the current month.
- **Paid** = sum of allocations to those dues.
- **Outstanding** = expected − paid.
- **Credit** = verified payments − allocations (paid in advance).
- **Available cash** = ledger in − ledger out, also split by account (cash, bank, bKash, Nagad, other).
