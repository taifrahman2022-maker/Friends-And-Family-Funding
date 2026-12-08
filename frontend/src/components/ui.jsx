import { useEffect } from 'react'
import { t } from '../i18n/index'
import useSlow from '../services/useSlow'

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="max-w-2xl">
        <h1 className="text-[28px] font-bold leading-tight text-brand-800">{t(title)}</h1>
        {subtitle && <p className="mt-1 text-[15px] leading-relaxed text-ink-soft">{t(subtitle)}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

const TONE = {
  default: { text: 'text-ink', stitch: 'border-brand-300' },
  good: { text: 'text-brand-600', stitch: 'border-brand-500' },
  warn: { text: 'text-marigold-700', stitch: 'border-marigold-500' },
  bad: { text: 'text-flag-500', stitch: 'border-flag-500' },
}

// A figure with a stitched edge in its tone colour.
export function StatCard({ label, value, hint, tone = 'default' }) {
  const tn = TONE[tone] || TONE.default
  return (
    <div className="card">
      <div className={`mb-2 h-0 w-12 border-t-[3px] border-dashed ${tn.stitch}`} aria-hidden="true" />
      <div className="text-sm font-medium text-ink-soft">{t(label)}</div>
      <div className={`mt-0.5 text-[26px] font-bold leading-tight tabular-nums ${tn.text}`}>{value}</div>
      {hint && <div className="mt-1 text-[13px] text-ink-faint">{t(hint)}</div>}
    </div>
  )
}

const BADGE = {
  paid: 'bg-brand-100 text-brand-800',
  verified: 'bg-brand-100 text-brand-800',
  partial: 'bg-marigold-100 text-marigold-700',
  pending: 'bg-marigold-100 text-marigold-700',
  unpaid: 'bg-flag-50 text-flag-700',
  rejected: 'bg-flag-50 text-flag-700',
  reversed: 'bg-brand-50 text-ink-soft',
  upcoming: 'bg-white text-ink-faint ring-1 ring-inset ring-brand-200',
  'not due': 'bg-brand-50 text-ink-faint',
  booster: 'bg-marigold-500 text-brand-900',
  in: 'bg-brand-100 text-brand-800',
  out: 'bg-flag-50 text-flag-700',
}

export function Badge({ children, kind }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-[13px] font-semibold ${BADGE[kind] || 'bg-brand-50 text-ink-soft'}`}>
      {t(children)}
    </span>
  )
}

export function Loading() {
  const slow = useSlow(true, 4000)
  return (
    <div className="py-10 text-center text-sm text-ink-faint" role="status">
      {t('Loading…')}
      {slow && <p className="mx-auto mt-2 max-w-xs">{t(WAKE_NOTE)}</p>}
    </div>
  )
}

export const WAKE_NOTE = 'The server is waking up after a quiet spell. This can take up to a minute; it is quick after that.'

export function ErrorBox({ error }) {
  if (!error) return null
  const details = error.details && typeof error.details === 'object' ? Object.entries(error.details) : []
  return (
    <div className="mb-4 rounded-lg border border-flag-500/30 bg-flag-50 p-3 text-sm text-flag-700" role="alert">
      <div className="font-medium">{t(error.message || String(error))}</div>
      {details.length > 0 && (
        <ul className="mt-1 list-disc pl-5">
          {details.map(([k, v]) => (
            <li key={k}>
              {k.replace(/_/g, ' ')}: {Array.isArray(v) ? v.join(', ') : String(v)}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function Modal({ title, onClose, children }) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-brand-900/50 p-0 backdrop-blur-[2px] sm:items-center sm:p-4" onClick={onClose}>
      <div
        className="max-h-[92vh] w-full overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:max-w-lg sm:rounded-2xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-xl font-bold text-brand-800">{t(title)}</h2>
          <button className="text-2xl leading-none text-ink-faint hover:text-ink" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Field({ label, children, hint }) {
  return (
    <label className="mb-3 block">
      <span className="label">{t(label)}</span>
      {children}
      {hint && <span className="mt-1 block text-[13px] text-ink-faint">{t(hint)}</span>}
    </label>
  )
}

export function Select({ options, ...props }) {
  return (
    <select className="input" {...props}>
      {options.map(([value, text]) => (
        <option key={value} value={value}>
          {t(text)}
        </option>
      ))}
    </select>
  )
}

export function Table({ head, children, empty = 'Nothing here yet.' }) {
  empty = t(empty)
  const rows = Array.isArray(children) ? children.filter(Boolean) : children
  return (
    <div className="overflow-x-auto rounded-xl border border-brand-100 bg-white shadow-card">
      <table className="min-w-full divide-y divide-brand-100">
        <thead className="bg-brand-50/70">
          <tr>
            {head.map((h) => (
              <th key={h} className="th">
                {t(h)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-brand-50">
          {Array.isArray(rows) && rows.length === 0 ? (
            <tr>
              <td className="td py-8 text-center text-ink-faint" colSpan={head.length}>
                {empty}
              </td>
            </tr>
          ) : (
            rows
          )}
        </tbody>
      </table>
    </div>
  )
}

// Ask for a written reason before a correction (reject / reverse).
export function ReasonModal({ title, confirmLabel, onSubmit, onClose }) {
  return (
    <Modal title={title} onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          onSubmit(new FormData(e.currentTarget).get('reason'))
        }}
      >
        <Field label="Reason" hint="Saved permanently in the ledger and audit log.">
          <textarea name="reason" className="input" rows={3} minLength={5} required />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t('Cancel')}
          </button>
          <button className="btn-danger">{t(confirmLabel)}</button>
        </div>
      </form>
    </Modal>
  )
}
