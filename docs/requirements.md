# Requirements

Source: *Friends And Family Funding — Complete Project Summary & Software Requirements Document* (project requirements finalized; 10 founding members; BDT).

## Funding structure
| Contribution type | Per member | Group (10) |
|---|---|---|
| 10 normal months × ৳1,000 | ৳10,000 | ৳100,000 |
| June booster | ৳2,000 | ৳20,000 |
| November booster | ৳2,000 | ৳20,000 |
| **Annual total** | **৳14,000** | **৳140,000** |

The booster is ৳2,000 total, replacing the normal ৳1,000 in June and November. These figures are checked by `backend/tests/test_finance.py`.

## Roles
| Permission | Super Admin | Admin | Treasurer | Accountant | Member |
|---|---|---|---|---|---|
| Appoint / change / remove Admins | ✓ | — | — | — | — |
| Manage accounts, roles, rules, audit log, backup | ✓ | ✓ (not Admins) | — | — | — |
| View dashboard, members, reports, ledger, yearly summary | ✓ | ✓ | ✓ | ✓ | ✓ |
| Record or verify money received | ✓ | ✓ | ✓ | ✓ 15th–30th only | own submission only |
| Reverse payments, expenses, ledger, investments, meetings | ✓ | ✓ | ✓ | — | — |
| Approve investments | group vote | group vote | group vote | group vote | group vote |

There is at most one Accountant. Nobody can verify a payment for their own account.

## Decisions made while building (change if the group disagrees)
- **Partial payments** are applied to the oldest unpaid month first. **Overpayments** are held as credit and applied to the next months automatically.
- Nobody can verify a payment for their **own** member account.
- Non-cash payments must include the transaction ID; the same ID cannot be submitted twice.
- Members can see every member's paid/outstanding totals (transparency); addresses and notes are visible only to finance roles and the member themselves.
- Receipts are stored as links (e.g. Google Drive) until the Document Center (Phase 6) adds uploads.
- Login sessions last 8 hours and end when the browser closes.

## Roadmap
1. Foundation ✅ 2. Member management ✅ 3. Funding system ✅ 4. Financial accounting ✅
5. Investment management (business profiles, proposals, voting, returns, per-business distribution policy)
6. Documents (Google Drive + uploads), meetings and minutes, notifications
7. Security testing, financial verification against historical records, backups, live deployment
