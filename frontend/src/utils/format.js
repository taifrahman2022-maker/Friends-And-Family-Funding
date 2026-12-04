// Money arrives from the API as 2-place strings ("14000.00"). Keep it that way for display;
// convert to Number only for charts.

import { getLang, locale, t } from '../i18n/index'

const grouping = {
  en: new Intl.NumberFormat('en-IN', { minimumFractionDigits: 0, maximumFractionDigits: 2 }),
  bn: new Intl.NumberFormat('bn-BD', { minimumFractionDigits: 0, maximumFractionDigits: 2 }),
}

// Amounts in taka with lakh grouping; Bangla digits when the site is in Bangla.
export function bdt(value) {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  if (Number.isNaN(n)) return '—'
  const sign = n < 0 ? '-' : ''
  return `${sign}৳${grouping[getLang()].format(Math.abs(n))}`
}

// Plain numbers (counts) in the current language's digits
export const num = (n) => grouping[getLang()].format(Number(n) || 0)

export function monthLabel(period) {
  // "2026-05" -> "May 2026"
  if (!period) return ''
  const [y, m] = period.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleString(locale(), { month: 'short', year: 'numeric', timeZone: 'UTC' })
}

export function dateLabel(iso) {
  if (!iso) return '—'
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso)
  return d.toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
}

export const METHODS = [
  ['cash', 'Hand cash'],
  ['bkash', 'bKash'],
  ['nagad', 'Nagad'],
  ['bank_transfer', 'Bank transfer'],
  ['other', 'Other'],
]
export const ACCOUNTS = [
  ['cash', 'Cash in hand'],
  ['bank', 'Bank'],
  ['bkash', 'bKash'],
  ['nagad', 'Nagad'],
  ['other', 'Other'],
]
export const EXPENSE_CATEGORIES = [
  ['bank_charges', 'Bank charges'],
  ['administration', 'Administration'],
  ['meeting', 'Meeting'],
  ['legal', 'Legal'],
  ['technology', 'Technology'],
  ['other', 'Other'],
]
export const ROLE_LABELS_EN = { super_admin: 'Super Admin', admin: 'Admin', treasurer: 'Treasurer', accountant: 'Accountant', member: 'Member' }
// translated on every read, so labels follow the language switch
export const ROLE_LABELS = new Proxy(ROLE_LABELS_EN, { get: (o, k) => (typeof k === 'string' && k in o ? t(o[k]) : o[k]) })

export const labelOf = (pairs, key) => t((pairs.find(([k]) => k === key) || [key, key])[1])

export function todayISO() {
  const d = new Date()
  const off = d.getTimezoneOffset() * 60000
  return new Date(d.getTime() - off).toISOString().slice(0, 10)
}

export const POLICIES = [
  ['equal', 'Equal shares for every active member'],
  ['contribution', 'In proportion to each member’s contributions'],
  ['reinvest', 'Reinvest all profits (no payouts)'],
  ['custom', 'Custom agreement'],
]

export const DOC_CATEGORIES = [
  ['group_agreements', 'Group agreements'],
  ['member_records', 'Member records'],
  ['payment_receipts', 'Payment receipts'],
  ['bank_statements', 'Bank statements'],
  ['financial_reports', 'Financial reports'],
  ['business_agreements', 'Business agreements'],
  ['investment_proposals', 'Investment proposals'],
  ['meeting_minutes', 'Meeting minutes'],
  ['other', 'Other'],
]

export function fileSize(bytes) {
  if (!bytes) return ''
  return bytes > 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`
}

export function dateTimeLabel(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(locale(), { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
