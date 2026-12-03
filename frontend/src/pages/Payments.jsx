import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge, ErrorBox, Loading, Modal, PageHeader, ReasonModal, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import RecordPayment from '../components/RecordPayment'
import ImportPayments from './ImportPayments'
import { bdt, dateLabel, labelOf, METHODS, monthLabel } from '../utils/format'

const TABS = [
  ['pending', 'Pending'],
  ['verified', 'Verified'],
  ['rejected', 'Rejected'],
  ['reversed', 'Reversed'],
  ['', 'All'],
]

export default function Payments() {
  const { user, isFinance, canReceive, canRecord } = useAuth()
  const [viewing, setViewing] = useState(null)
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
        subtitle={canRecord ? 'Record money received by bKash, Nagad or hand cash. Add a photo or screenshot as proof.' : 'Your payments as recorded by the accountant. Pay by bKash, Nagad or hand cash; the accountant records it between the 15th and the 30th.'}
        actions={
          <>
            {isFinance && (
              <button className="btn-secondary" onClick={() => setImporting(true)}>
                Import past payments
              </button>
            )}
            {canRecord && (
              <button className="btn-primary" onClick={() => setSubmitting(true)}>
                Record payment
              </button>
            )}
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
                {p.receipt_document_id && (
                  <button className="ml-2 text-brand-600 underline" onClick={() => setViewing(p)}>
                    photo
                  </button>
                )}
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

      {viewing && <ReceiptViewer payment={viewing} onClose={() => setViewing(null)} />}
      {submitting && (
        <RecordPayment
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

function ReceiptViewer({ payment, onClose }) {
  const [src, setSrc] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    let url
    api
      .blob(`/api/documents/${payment.receipt_document_id}/download`)
      .then((b) => setSrc((url = URL.createObjectURL(b))))
      .catch(setError)
    return () => url && URL.revokeObjectURL(url)
  }, [payment.receipt_document_id])
  return (
    <Modal title={`Proof: ${payment.member_name}, ${bdt(payment.amount)}`} onClose={onClose}>
      <ErrorBox error={error} />
      {src ? <img src={src} alt="Payment proof" className="w-full rounded-lg" /> : !error && <Loading />}
    </Modal>
  )
}
