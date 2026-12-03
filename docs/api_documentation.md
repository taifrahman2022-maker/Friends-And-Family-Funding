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
