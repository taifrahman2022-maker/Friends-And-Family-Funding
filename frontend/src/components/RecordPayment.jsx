import { useEffect, useRef, useState } from 'react'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, todayISO } from '../utils/format'
import { compressImage } from '../utils/image'
import { ErrorBox, Field, Modal } from './ui'

const METHODS = [
  { key: 'bkash', label: 'bKash', tint: 'border-[#E2136E] bg-[#FDECF4] text-[#A30D50]' },
  { key: 'nagad', label: 'Nagad', tint: 'border-[#F26A21] bg-[#FEF0E7] text-[#B04A12]' },
  { key: 'cash', label: 'Hand cash', tint: 'border-brand-600 bg-brand-50 text-brand-800' },
]

// The accountant's form: who paid, how much, how, and a photo or screenshot as proof.
// With `payment` it edits an existing record instead (any month).
export default function RecordPayment({ preset = {}, payment = null, window: w, onClose, onSaved }) {
  const { user } = useAuth()
  const editing = Boolean(payment)
  const members = useApi(preset.member_id && !editing ? null : '/api/members')
  const [memberId, setMemberId] = useState(payment?.member_id || preset.member_id || '')
  const [amount, setAmount] = useState(payment ? String(Number(payment.amount)) : preset.amount ? String(Number(preset.amount)) : '1000')
  const [paidOn, setPaidOn] = useState(payment?.paid_on || todayISO())
  const [method, setMethod] = useState(payment && ['bkash', 'nagad', 'cash'].includes(payment.method) ? payment.method : 'bkash')
  const [reference, setReference] = useState(payment?.reference || '')
  const [reason, setReason] = useState('')
  const [photo, setPhoto] = useState(null)
  const [preview, setPreview] = useState(null)
  const [dupe, setDupe] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const cameraRef = useRef(null)
  const galleryRef = useRef(null)

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview])

  const closed = user.role === 'accountant' && w && !w.open
  const ownAccount = Number(memberId) === user.member_id

  async function pick(e) {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    const small = await compressImage(f)
    setPhoto(small)
    setPreview(URL.createObjectURL(small))
  }

  async function save(e) {
    e.preventDefault()
    const fd = new FormData()
    fd.set('member_id', memberId)
    fd.set('amount', amount)
    fd.set('paid_on', paidOn)
    fd.set('method', method)
    if (editing) fd.set('reference', method !== 'cash' ? reference.trim() : '')
    else if (method !== 'cash' && reference.trim()) fd.set('reference', reference.trim())
    if (photo) fd.set('receipt', photo, photo.name || 'receipt.jpg')
    if (dupe && !editing) fd.set('confirm_duplicate', 'true')
    if (editing && reason.trim()) fd.set('reason', reason.trim())
    setBusy(true)
    setError(null)
    try {
      if (editing) await api.patch(`/api/payments/${payment.id}`, fd)
      else await api.upload('/api/payments', fd)
      onSaved()
    } catch (err) {
      if (err.status === 409 && err.details?.possible_duplicate_of) setDupe(true)
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title={editing ? `Edit payment of ${payment.member_name}` : preset.member_name ? `Payment from ${preset.member_name}` : 'Record a payment'} onClose={onClose}>
      {closed ? (
        <p className="rounded-lg bg-marigold-50 p-3 text-[15px] text-marigold-700">
          Payments can be recorded from the {w.start_day}th to the {w.end_day}th. The next window opens {dateLabel(w.next_open)}.
        </p>
      ) : (
        <form onSubmit={save}>
          <ErrorBox error={error} />
          {(editing || !preset.member_id) && (
            <Field label="Member">
              <select className="input" value={memberId} onChange={(e) => setMemberId(e.target.value)} required>
                <option value="">Choose member…</option>
                {(members.data || [])
                  .filter((m) => m.status === 'active')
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

          {method !== 'cash' && (
            <Field label="Transaction ID" hint="From the SMS. You can skip it if you add a screenshot.">
              <input className="input font-mono uppercase" value={reference} onChange={(e) => setReference(e.target.value)} autoComplete="off" />
            </Field>
          )}

          <div className="mb-4">
            <span className="label">Photo or screenshot {method === 'cash' ? '(optional)' : ''}</span>
            {editing && payment.receipt_document_id && !preview && (
              <p className="mb-2 text-sm text-ink-faint">A photo is already attached. Add a new one only to replace it.</p>
            )}
            {preview ? (
              <div className="relative overflow-hidden rounded-xl border border-brand-100 bg-brand-50">
                <img src={preview} alt="Payment proof" className="max-h-64 w-full object-contain" />
                <button type="button" className="btn-secondary absolute right-2 top-2 px-2 py-1 text-xs" onClick={() => { setPhoto(null); setPreview(null) }}>
                  Remove
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-2">
                <button type="button" className="btn-secondary py-3" onClick={() => cameraRef.current?.click()}>
                  Take photo
                </button>
                <button type="button" className="btn-secondary py-3" onClick={() => galleryRef.current?.click()}>
                  Add screenshot
                </button>
              </div>
            )}
            <input ref={cameraRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={pick} />
            <input ref={galleryRef} type="file" accept="image/*" className="hidden" onChange={pick} />
          </div>

          {editing && (
            <Field label="What was wrong? (optional)" hint="Saved in the history so everyone can see why it changed.">
              <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. wrong amount typed" maxLength={300} />
            </Field>
          )}
          {ownAccount && !editing && <p className="mb-3 text-sm text-marigold-700">This is your own payment, so another Admin will need to verify it.</p>}
          {dupe && <p className="mb-3 text-sm text-marigold-700">A payment with the same amount and date already exists. Press Save again only if this is a second payment.</p>}

          <button className="btn-primary w-full py-3 text-base" disabled={busy || !memberId}>
            {busy ? 'Saving…' : editing ? 'Save changes' : `Save ${bdt(amount || 0)} received`}
          </button>
        </form>
      )}
    </Modal>
  )
}
