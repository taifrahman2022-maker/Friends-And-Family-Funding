# API reference

All endpoints are under `/api`, take and return JSON, and need `Authorization: Bearer <token>` unless marked public. Money is sent and returned as strings like `"1000.00"`. Errors look like `{"error": "...", "details": {...}}`.

## Auth
| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/auth/login` | public | `{email, password}` → `{token, user}` |
| GET | `/auth/me` | any | current user |
| POST | `/auth/change-password` | any | `{current_password, new_password}` |
| GET | `/auth/invite/<token>` | public | invitation details |
| POST | `/auth/accept-invite` | public | `{token, password}` → `{token, user}` |

## Members
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/members?year=` | any | all members with summary |
| POST | `/members` | super admin | `{full_name, joined_on, phone?, email?, is_founding?, create_login?, role?, initial_password?}` |
| GET | `/members/<id>?year=` | any | profile, month-by-month dues, payments |
| PATCH | `/members/<id>` | super admin | profile fields, `status` |

## Payments
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/payments?status=&member_id=` | any (members see own) | |
| POST | `/payments` | any | `{amount, paid_on, method, reference?, receipt_url?, note?, member_id?, verify_now?, account?, confirm_duplicate?}` |
| POST | `/payments/<id>/verify` | finance | `{account?}` |
| POST | `/payments/<id>/reject` | finance | `{reason}` |
| POST | `/payments/<id>/reverse` | finance | `{reason}` — posts a ledger reversal |

## Ledger and expenses
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/transactions?type=&account=&member_id=&from=&to=` | any | `{balances, transactions}` |
| POST | `/transactions` | finance | `{txn_type: deposit/withdrawal/adjustment, amount, txn_date, account, description, direction?}` |
| POST | `/transactions/transfer` | finance | `{from_account, to_account, amount, txn_date, description?}` |
| POST | `/transactions/<id>/reverse` | finance | `{reason}` |
| GET | `/expenses?year=` | any | |
| POST | `/expenses` | finance | `{expense_date, category, amount, description, paid_from, receipt_url?}` |

## Reports
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/dashboard` | any | |
| GET | `/reports?kind=monthly&year=&month=` / `kind=annual&year=` | any | |
| GET | `/reports/export?...&format=pdf|xlsx` | any | file download |

## Admin
| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/admin/invitations` | super admin | `{member_id, email, role}` → one-time `link` |
| GET / PATCH | `/admin/users`, `/admin/users/<id>` | super admin | `{role?, is_active?, reset_password?}` |
| GET / POST | `/admin/rules` | any / super admin | `{effective_from, normal_amount, booster_amount, booster_months}` |
| POST | `/admin/dues/generate` | finance | `{through: "YYYY-MM"}` |
| GET | `/admin/audit-logs?limit=` | super admin | |


## Proposals and voting
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/proposals?status=` | any | open proposals are closed automatically once decided or past the deadline |
| POST | `/proposals` | any | `{kind: investment/general, title, description, voting_deadline, threshold_pct?, business_name, amount_requested, distribution_policy, policy_notes?, document_url?}` |
| GET | `/proposals/<id>` | any | includes the full ballot |
| POST | `/proposals/<id>/vote` | active members | `{choice: yes/no/abstain, comment?}`; can be changed while open |
| POST | `/proposals/<id>/withdraw` | proposer / super admin | |
| POST | `/proposals/<id>/close` | finance | `{reason}`; counts with the same rule |

## Investments
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/investments` | any | with cash position |
| POST | `/investments` | finance | `{proposal_id, start_date, name?, partners?, group_ownership_pct?, agreement_url?}`; proposal must be approved |
| GET / PATCH | `/investments/<id>` | any / finance | |
| POST | `/investments/<id>/entries` | finance | `{kind, amount, txn_date, account?, description?, document_url?}` |
| GET | `/investments/<id>/distribution-preview?amount=` | any | shares under the current policy |
| POST | `/investments/<id>/distribute` | finance | `{amount, txn_date, account, shares? (custom only)}` |
| POST | `/investments/<id>/entries/<eid>/reverse` | finance | `{reason}` |
| POST | `/investments/<id>/policy` | finance | `{policy, notes?, effective_from, proposal_id}` (approved proposal required) |


## Documents, meetings, notifications
| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/documents?category=&investment_id=&meeting_id=&member_id=&archived=1` | any | treasurer-only files hidden from other members |
| POST | `/documents` | any | multipart with `file` (upload) or JSON with `url` (link); `{title, category, visibility?, document_date?, member_id?, investment_id?, meeting_id?, confirm_duplicate?}` |
| GET | `/documents/<id>/download` | any with access | attachment |
| POST | `/documents/<id>/archive` | uploader / finance | `{reason}` |
| GET / POST | `/meetings` | any / finance | `{title, scheduled_at (ISO with timezone), location?, agenda?}` |
| GET / PATCH | `/meetings/<id>` | any / finance | `{status?, minutes?, decisions?, ...}` |
| PUT | `/meetings/<id>/attendance` | finance | `{attendance: [{member_id, status: present/absent/excused/null}]}` |
| GET | `/notifications?unread=1` | own | `{unread, items}` |
| POST | `/notifications/read` | own | `{ids: [...]}` or `{all: true}` |
| POST | `/admin/reminders` | finance | `{kind: dues/booster, email?}` |

| GET | `/payments/import/template` | finance | CSV template |
| POST | `/payments/import` | finance | multipart `file` + `dry_run`, or JSON `{csv, dry_run}`; saves only if no row has errors |
| GET | `/admin/backup.xlsx` | super admin | every table, passwords and file bytes excluded |
