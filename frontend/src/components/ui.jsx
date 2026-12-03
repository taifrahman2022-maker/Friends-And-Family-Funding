import { useEffect } from 'react'

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export function StatCard({ label, value, hint, tone = 'default' }) {
  const tones = {
    default: 'text-slate-900',
    good: 'text-emerald-700',
    warn: 'text-amber-700',
    bad: 'text-red-700',
  }
  return (
    <div className="card">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-1 text-2xl font-semibold tabular-nums ${tones[tone]}`}>{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  )
}

const BADGE = {
  paid: 'bg-emerald-100 text-emerald-800',
  verified: 'bg-emerald-100 text-emerald-800',
  partial: 'bg-amber-100 text-amber-800',
  pending: 'bg-amber-100 text-amber-800',
  unpaid: 'bg-red-100 text-red-800',
  rejected: 'bg-red-100 text-red-800',
  reversed: 'bg-slate-200 text-slate-700',
  booster: 'bg-violet-100 text-violet-800',
  in: 'bg-emerald-100 text-emerald-800',
  out: 'bg-red-100 text-red-800',
}

export function Badge({ children, kind }) {
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${BADGE[kind] || 'bg-slate-100 text-slate-700'}`}>
      {children}
    </span>
  )
}

export function Loading() {
  return <div className="py-10 text-center text-sm text-slate-500">Loading…</div>
}

export function ErrorBox({ error }) {
  if (!error) return null
  const details = error.details && typeof error.details === 'object' ? Object.entries(error.details) : []
  return (
    <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800" role="alert">
      <div className="font-medium">{error.message || String(error)}</div>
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
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4" onClick={onClose}>
      <div
        className="max-h-[92vh] w-full overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:max-w-lg sm:rounded-2xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button className="text-2xl leading-none text-slate-400 hover:text-slate-700" onClick={onClose} aria-label="Close">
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
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  )
}

export function Select({ options, ...props }) {
  return (
    <select className="input" {...props}>
      {options.map(([value, text]) => (
        <option key={value} value={value}>
          {text}
        </option>
      ))}
    </select>
  )
}

export function Table({ head, children, empty = 'Nothing here yet.' }) {
  const rows = Array.isArray(children) ? children.filter(Boolean) : children
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="min-w-full divide-y divide-slate-200">
        <thead className="bg-slate-50">
          <tr>
            {head.map((h) => (
              <th key={h} className="th">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {Array.isArray(rows) && rows.length === 0 ? (
            <tr>
              <td className="td py-8 text-center text-slate-400" colSpan={head.length}>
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
            Cancel
          </button>
          <button className="btn-danger">{confirmLabel}</button>
        </div>
      </form>
    </Modal>
  )
}
