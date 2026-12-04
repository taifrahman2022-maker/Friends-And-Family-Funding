import { useState } from 'react'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, monthLabel, todayISO } from '../utils/format'
import { ErrorBox, Field, Modal } from './ui'
import { t } from '../i18n/index'

const METHODS = [
  { key: 'bkash', label: 'bKash', tint: 'border-[#E2136E] bg-[#FDECF4] text-[#A30D50]' },
  { key: 'nagad', label: 'Nagad', tint: 'border-[#F26A21] bg-[#FEF0E7] text-[#B04A12]' },
  { key: 'cash', label: 'Hand cash', tint: 'border-brand-600 bg-brand-50 text-brand-800' },
]

// A sensible date for money received for a month: today for this month, the 15th for past months.
export function defaultDateFor(period) {
  const today = todayISO()
  if (!period || period >= today.slice(0, 7)) return today
  return `${period}-15`
}

// "Receive money": who paid, how much, how, and when. With `payment` it corrects an existing record.
export default function RecordPayment({ preset = {}, payment = null, window: w, onClose, onSaved }) {
  const { user } = useAuth()
  const editing = Boolean(payment)
  const members = useApi(preset.member_id && !editing ? null : '/api/members')
  const forPeriod = payment?.for_period || preset.for_period || null
  const [memberId, setMemberId] = useState(payment?.member_id || preset.member_id || '')
  const [amount, setAmount] = useState(payment ? String(Number(payment.amount)) : preset.amount ? String(Number(preset.amount)) : '1000')
  const [paidOn, setPaidOn] = useState(payment?.paid_on || defaultDateFor(forPeriod))
  const [method, setMethod] = useState(payment && ['bkash', 'nagad', 'cash'].includes(payment.method) ? payment.method : 'bkash')
  const [dupe, setDupe] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const closed = user.role === 'accountant' && w && !w.open

  async function save(e) {
    e.preventDefault()
    const body = { member_id: Number(memberId), amount, paid_on: paidOn, method }
    if (forPeriod && !editing) body.for_period = forPeriod
    if (dupe && !editing) body.confirm_duplicate = true
    setBusy(true)
    setError(null)
    try {
      if (editing) await api.patch(`/api/payments/${payment.id}`, body)
      else await api.post('/api/payments', body)
      onSaved()
    } catch (err) {
      if (err.status === 409 && err.details?.possible_duplicate_of) setDupe(true)
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const name = payment?.member_name || preset.member_name
  const title = editing ? t('Edit payment of {name}', { name }) : name ? t('Receive money from {name}', { name }) : t('Receive money')

  return (
    <Modal title={title} onClose={onClose}>
      {closed ? (
        <p className="rounded-lg bg-marigold-50 p-3 text-[15px] text-marigold-700">
          {t('Money can be recorded from the {start}th to the {end}th. The next window opens {date}.', { start: w.start_day, end: w.end_day, date: dateLabel(w.next_open) })}
        </p>
      ) : (
        <form onSubmit={save}>
          <ErrorBox error={error} />
          {forPeriod && (
            <p className="mb-3 rounded-lg bg-brand-50 px-3 py-2 text-[15px] text-brand-800">
              {t('For {month}', { month: monthLabel(forPeriod) })}
            </p>
          )}
          {(editing || !preset.member_id) && (
            <Field label="Member">
              <select className="input" value={memberId} onChange={(e) => setMemberId(e.target.value)} required>
                <option value="">{t("Choose member…")}</option>
                {(members.data || [])
                  .filter((m) => m.status === 'active' || m.id === payment?.member_id)
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.full_name}
                    </option>
                  ))}
              </select>
            </Field>
          )}

          <div className="mb-3 grid grid-cols-3 gap-2" role="radiogroup" aria-label="How was it paid?">
            {METHODS.map((m) => (
              <button
                type="button"
                key={m.key}
                role="radio"
                aria-checked={method === m.key}
                onClick={() => setMethod(m.key)}
                className={`rounded-xl border-2 px-2 py-3 text-[15px] font-bold transition-colors ${method === m.key ? m.tint : 'border-brand-100 bg-white text-ink-soft'}`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <Field label="Amount (৳)">
              <input className="input text-lg font-semibold" type="number" inputMode="decimal" min="1" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required />
            </Field>
            <Field label="Date received">
              <input className="input" type="date" max={todayISO()} value={paidOn} onChange={(e) => setPaidOn(e.target.value)} required />
            </Field>
          </div>

          {dupe && <p className="mb-3 text-sm text-marigold-700">{t("A payment with the same amount and date already exists. Press again only if this is a second payment.")}</p>}

          <button className="btn-primary mt-1 w-full py-3 text-base" disabled={busy || !memberId}>
            {busy ? t('Saving…') : editing ? t('Save changes') : t('Receive {amount}', { amount: bdt(amount || 0) })}
          </button>
        </form>
      )}
    </Modal>
  )
}
