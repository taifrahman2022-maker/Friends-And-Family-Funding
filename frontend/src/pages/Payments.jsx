import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, ReasonModal, Select, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import ImportPayments from './ImportPayments'
import { ACCOUNTS, bdt, dateLabel, labelOf, METHODS, monthLabel, todayISO } from '../utils/format'

const TABS = [
  ['pending', 'Pending'],
  ['verified', 'Verified'],
  ['rejected', 'Rejected'],
  ['reversed', 'Reversed'],
  ['', 'All'],
]

export default function Payments() {
  const { user, isFinance, canReceive } = useAuth()
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? (canReceive ? 'pending' : '')
  const { data, error, loading, reload } = useApi(`/api/payments${status ? `?status=${status}` : ''}`)
  const [submitting, setSubmitting] = useState(false)
  const [importing, setImporting] = useState(false)
  const [reasonFor, setReasonFor] = useState(null) // {payment, action}
  const [actionError, setActionError] = useState(null)

  async function act(path, body = {}) {
    setActionError(null)
    try {
      await api.post(path, body)
      reload()
    } catch (err) {
      setActionError(err)
    }
  }

  return (
    <>
      <PageHeader
        title="Payments"
        subtitle={canReceive ? 'Check each submission against the bKash, Nagad or bank record before verifying it.' : 'Submit your payment details here. The accountant or treasurer verifies them.'}
        actions={
          <>
            {isFinance && (
              <button className="btn-secondary" onClick={() => setImporting(true)}>
                Import past payments
              </button>
            )}
            <button className="btn-primary" onClick={() => setSubmitting(true)}>
              {canReceive ? 'Record payment' : 'Submit my payment'}
            </button>
          </>
        }
      />
      <div className="mb-4 flex flex-wrap gap-1">
        {TABS.map(([k, label]) => (
          <button
            key={k}
            onClick={() => setParams(k ? { status: k } : { status: '' })}
            className={`rounded-full px-3 py-1 text-sm ${status === k ? 'bg-brand-600 text-white' : 'bg-white text-ink-soft ring-1 ring-brand-100'}`}
          >
            {label}
          </button>
        ))}
      </div>
      <ErrorBox error={error || actionError} />
      {loading && !data ? (
        <Loading />
      ) : (
        <Table head={['Member', 'Paid on', 'Amount', 'Method', 'Reference', 'Status', 'Applied to', '']} empty="No payments in this list.">
          {(data || []).map((p) => (
            <tr key={p.id}>
              <td className="td font-medium">{p.member_name}</td>
              <td className="td">{dateLabel(p.paid_on)}</td>
              <td className="td tabular-nums">{bdt(p.amount)}</td>
              <td className="td">{labelOf(METHODS, p.method)}</td>
              <td className="td font-mono text-xs">
                {p.reference || '—'}
                {p.receipt_url && (
                  <a href={p.receipt_url} target="_blank" rel="noreferrer" className="ml-2 text-brand-600 underline">
                    receipt
                  </a>
                )}
              </td>
              <td className="td">
                <Badge kind={p.status}>{p.status}</Badge>
                {p.rejection_reason && <div className="mt-1 max-w-[12rem] whitespace-normal text-xs text-ink-soft">{p.rejection_reason}</div>}
              </td>
              <td className="td text-xs text-ink-soft">{p.allocations.map((a) => monthLabel(a.period)).join(', ') || '—'}</td>
              <td className="td text-right">
                {canReceive && p.status === 'pending' && p.member_id !== user.member_id && (
                  <div className="flex justify-end gap-1">
                    <button className="btn-primary px-2 py-1" onClick={() => act(`/api/payments/${p.id}/verify`)}>
                      Verify
                    </button>
                    <button className="btn-secondary px-2 py-1" onClick={() => setReasonFor({ payment: p, action: 'reject' })}>
                      Reject
                    </button>
                  </div>
                )}
                {isFinance && p.status === 'verified' && (
                  <button className="btn-secondary px-2 py-1" onClick={() => setReasonFor({ payment: p, action: 'reverse' })}>
                    Reverse
                  </button>
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}

      {submitting && (
        <SubmitPayment
          onClose={() => setSubmitting(false)}
          onSaved={() => {
            setSubmitting(false)
            reload()
          }}
        />
      )}
      {importing && <ImportPayments onClose={() => setImporting(false)} onSaved={reload} />}
      {reasonFor && (
        <ReasonModal
          title={reasonFor.action === 'reject' ? `Reject payment from ${reasonFor.payment.member_name}` : `Reverse verified payment of ${bdt(reasonFor.payment.amount)}`}
          confirmLabel={reasonFor.action === 'reject' ? 'Reject' : 'Reverse payment'}
          onClose={() => setReasonFor(null)}
          onSubmit={async (reason) => {
            await act(`/api/payments/${reasonFor.payment.id}/${reasonFor.action}`, { reason })
            setReasonFor(null)
          }}
        />
      )}
    </>
  )
}

export function SubmitPayment({ onClose, onSaved, preset = {} }) {
  const { user, canReceive: isFinance } = useAuth()
  const members = useApi(isFinance ? '/api/members' : null)
  const [method, setMethod] = useState('bkash')
  const [error, setError] = useState(null)
  const [dupeOf, setDupeOf] = useState(null)

  async function onSubmit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    const body = {
      amount: f.amount,
      paid_on: f.paid_on,
      method,
      reference: f.reference || null,
      receipt_url: f.receipt_url || null,
      note: f.note || null,
      confirm_duplicate: Boolean(dupeOf),
    }
    if (isFinance) {
      body.member_id = Number(f.member_id)
      body.verify_now = f.verify_now === 'on'
      if (body.verify_now && f.account) body.account = f.account
    }
    try {
      await api.post('/api/payments', body)
      onSaved()
    } catch (err) {
      if (err.status === 409 && err.details?.possible_duplicate_of) setDupeOf(err.details.possible_duplicate_of)
      setError(err)
    }
  }

  const memberOptions = (members.data || []).filter((m) => m.status === 'active').map((m) => [m.id, m.full_name])

  return (
    <Modal title={isFinance ? 'Record a payment' : 'Submit my payment'} onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        {isFinance && (
          <Field label="Member">
            <Select name="member_id" key={memberOptions.length} defaultValue={preset.member_id || user.member_id || ''} options={[['', 'Choose member…'], ...memberOptions]} required />
          </Field>
        )}
        <div className="grid grid-cols-2 gap-3">
          <Field label="Amount (৳)" hint="Normal month 1,000. May & November 2,000.">
            <input name="amount" type="number" min="1" step="0.01" className="input" defaultValue={preset.amount ? Number(preset.amount) : 1000} required />
          </Field>
          <Field label="Date paid">
            <input name="paid_on" type="date" max={todayISO()} defaultValue={todayISO()} className="input" required />
          </Field>
        </div>
        <Field label="Method">
          <Select value={method} onChange={(e) => setMethod(e.target.value)} options={METHODS} />
        </Field>
        {method !== 'cash' && (
          <Field label="Transaction ID / reference" hint="Exactly as shown in the bKash/Nagad/bank message. Used to stop duplicates.">
            <input name="reference" className="input font-mono" required />
          </Field>
        )}
        <Field label="Receipt link (optional)" hint="A Google Drive or photo link to the receipt or screenshot.">
          <input name="receipt_url" type="url" className="input" placeholder="https://" />
        </Field>
        <Field label="Note (optional)">
          <input name="note" className="input" placeholder="e.g. includes next month in advance" />
        </Field>
        {isFinance && (
          <div className="mb-3 rounded-lg bg-brand-50 p-3">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" name="verify_now" defaultChecked={Boolean(preset.member_id)} /> I have checked the money arrived. Verify now.
            </label>
            <Field label="Received into (optional)">
              <Select name="account" defaultValue="" options={[['', 'Same as method'], ...ACCOUNTS]} />
            </Field>
          </div>
        )}
        {dupeOf && (
          <p className="mb-3 rounded-lg bg-marigold-50 p-2 text-sm text-marigold-700">
            Looks like payment #{dupeOf}. Press Submit again only if this really is a second, separate payment.
          </p>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="btn-primary">Submit</button>
        </div>
      </form>
    </Modal>
  )
}
