import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from 'chart.js'
import { useEffect, useState } from 'react'
import { Bar } from 'react-chartjs-2'
import { Link, useSearchParams } from 'react-router-dom'
import MemberCalendar from '../components/MemberCalendar'
import RecordPayment from '../components/RecordPayment'
import { Badge, ErrorBox, Loading, Modal, PageHeader, ReasonModal } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { usePrefs } from '../services/prefs'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, labelOf, METHODS, monthLabel, num } from '../utils/format'
import ImportPayments from './ImportPayments'
import { t } from '../i18n/index'
import { tr } from '../i18n/tr'

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend)

const METHOD_TINT = {
  bkash: 'bg-[#FDECF4] text-[#A30D50]',
  nagad: 'bg-[#FEF0E7] text-[#B04A12]',
  cash: 'bg-brand-50 text-brand-800',
}

// Payment history: a chart of every month, then the payment records of the chosen month.
// Everyone can look; the accountant and Admins can also record, correct and delete.
export default function Payments() {
  const { user, isFinance, canReceive, canRecord } = useAuth()
  const { isDark } = usePrefs()
  const [params, setParams] = useSearchParams()
  const months = useApi('/api/payments/months')
  const list = months.data || []
  const month = params.get('month') || list[list.length - 1]?.month
  const history = useApi(month ? `/api/payments/history?month=${month}` : null)
  const [modal, setModal] = useState(null) // record | import | {edit} | {remove} | {reject} | {photo}
  const [error, setError] = useState(null)

  const setMonth = (m) => setParams(m ? { month: m } : {})
  const idx = list.findIndex((m) => m.month === month)
  const info = list[idx]
  const refresh = () => {
    months.reload()
    history.reload()
  }

  async function act(fn) {
    setError(null)
    try {
      await fn()
      refresh()
    } catch (err) {
      setError(err)
    }
  }

  const chart = {
    labels: list.map((m) => monthLabel(m.month).replace(' 20', " '")),
    datasets: [
      { label: t('Expected'), data: list.map((m) => Number(m.expected)), backgroundColor: isDark ? '#2E4A3C' : '#D5E8DD', borderRadius: 4 },
      {
        label: t('Received'),
        data: list.map((m) => Number(m.received)),
        backgroundColor: list.map((m) => (m.month === month ? '#E3A13A' : isDark ? '#3F8F6A' : '#145E42')),
        borderRadius: 4,
      },
    ],
  }

  return (
    <>
      <PageHeader
        title="Payment history"
        subtitle={
          canRecord
            ? 'Pick a member and a month to receive or correct money. Below, every payment month by month.'
            : 'Every month since the start. Pick a month to see who paid. Payments are recorded by the accountant.'
        }
        actions={
          <>
            {isFinance && (
              <button className="btn-secondary" onClick={() => setModal('import')}>
                {t("Import past payments")}
              </button>
            )}
            {canRecord && (
              <button className="btn-primary" onClick={() => setModal('record')}>
                {t("Receive money")}
              </button>
            )}
          </>
        }
      />
      <ErrorBox error={error || months.error || history.error} />
      {list.length > 0 && <MemberCalendar months={list} onChanged={refresh} />}

      {months.loading && !months.data ? (
        <Loading />
      ) : (
        <div className="card mb-5">
          <div className="h-56 sm:h-64">
            <Bar
              data={chart}
              options={{
                maintainAspectRatio: false,
                onClick: (_, els) => els.length && setMonth(list[els[0].index].month),
                onHover: (e, els) => (e.native.target.style.cursor = els.length ? 'pointer' : 'default'),
                plugins: {
                  legend: { position: 'bottom', labels: { boxWidth: 12 } },
                  tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${bdt(c.raw)}` } },
                },
                scales: { y: { ticks: { callback: (v) => bdt(v) } }, x: { grid: { display: false } } },
              }}
            />
          </div>
          <p className="mt-2 text-center text-[13px] text-ink-faint">{t("All members. Tap a month's bar to list its payments below.")}</p>
        </div>
      )}

      {month && (
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div className="flex items-center gap-2">
            <button className="btn-secondary px-3" disabled={idx <= 0} onClick={() => setMonth(list[idx - 1].month)} aria-label="Previous month">
              ‹
            </button>
            <select className="input w-auto text-base font-semibold" value={month} onChange={(e) => setMonth(e.target.value)} aria-label="Month">
              {[...list].reverse().map((m) => (
                <option key={m.month} value={m.month}>
                  {monthLabel(m.month)}
                </option>
              ))}
            </select>
            <button className="btn-secondary px-3" disabled={idx >= list.length - 1} onClick={() => setMonth(list[idx + 1].month)} aria-label="Next month">
              ›
            </button>
          </div>
          {info && (
            <p className="text-[15px] text-ink-soft">
              {tr('{amount} received in {month} from {n} payment(s).', { amount: <b className="text-brand-700">{bdt(info.received)}</b>, month: monthLabel(month), n: info.payments })}{' '}
              {Number(info.expected) > 0 && t('Expected for the month: {amount}.', { amount: bdt(info.expected) })}
            </p>
          )}
        </div>
      )}

      {history.loading && !history.data ? (
        <Loading />
      ) : (
        history.data && (
          <ul className="divide-y divide-brand-50 overflow-hidden rounded-xl border border-brand-100 bg-white shadow-card">
            {history.data.payments.length === 0 && (
              <li className="p-8 text-center text-ink-faint">
                {t('No payments recorded in {month}.', { month: monthLabel(month) })}{' '}
                {canRecord && (
                  <button className="text-brand-600 underline" onClick={() => setModal('record')}>
                    {t("Receive money")}
                  </button>
                )}
              </li>
            )}
            {history.data.payments.map((p) => {
              const own = p.member_id === user.member_id
              const canChange = canRecord && (!own || ['admin', 'super_admin'].includes(user.role))
              return (
                <li key={p.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
                  <div className="w-16 shrink-0 text-center">
                    <div className="text-xl font-bold leading-none text-brand-800">{num(p.paid_on.slice(8, 10))}</div>
                    <div className="text-[13px] text-ink-faint">{monthLabel(p.paid_on.slice(0, 7)).split(' ')[0]}</div>
                  </div>
                  <div className="min-w-0 flex-1">
                    <Link to={`/members/${p.member_id}`} className="font-semibold text-ink hover:underline">
                      {p.member_name}
                    </Link>
                    <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[13px] text-ink-soft">
                      <span className={`rounded-full px-2 py-0.5 font-semibold ${METHOD_TINT[p.method] || 'bg-slate-100'}`}>{labelOf(METHODS, p.method)}</span>
                      {p.reference && <span className="font-mono">{p.reference}</span>}
                      {p.allocations.length > 0 && <span>{t('for {months}', { months: p.allocations.map((a) => monthLabel(a.period)).join(', ') })}</span>}
                      {p.status === 'pending' && <Badge kind="pending">{t("waiting for check")}</Badge>}
                      {p.edited_at && <span className="text-marigold-700">{t('edited {date}', { date: dateLabel(p.edited_at) })}</span>}
                    </div>
                  </div>
                  <div className="text-right text-lg font-bold tabular-nums text-ink">{bdt(p.amount)}</div>
                  <div className="flex w-full flex-wrap justify-end gap-1.5 sm:w-auto">
                    {p.receipt_document_id ? (
                      <button className="btn-secondary px-2.5 py-1 text-sm" onClick={() => setModal({ photo: p })}>
                        {t("Photo")}
                      </button>
                    ) : (
                      p.has_receipt && <span className="self-center text-[13px] text-ink-faint">{t("photo on file")}</span>
                    )}
                    {canReceive && p.status === 'pending' && !own && (
                      <>
                        <button className="btn-primary px-2.5 py-1 text-sm" onClick={() => act(() => api.post(`/api/payments/${p.id}/verify`))}>
                          {t("Verify")}
                        </button>
                        <button className="btn-secondary px-2.5 py-1 text-sm" onClick={() => setModal({ reject: p })}>
                          {t("Reject")}
                        </button>
                      </>
                    )}
                    {canChange && (
                      <>
                        <button className="btn-secondary px-2.5 py-1 text-sm" onClick={() => setModal({ edit: p })}>
                          {t("Edit")}
                        </button>
                        {p.status === 'verified' && (
                          <button className="btn-secondary px-2.5 py-1 text-sm text-flag-700 hover:bg-flag-50" onClick={() => setModal({ remove: p })}>
                            {t("Delete")}
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )
      )}

      {modal === 'record' && (
        <RecordPayment
          onClose={() => setModal(null)}
          onSaved={() => {
            setModal(null)
            refresh()
          }}
        />
      )}
      {modal?.edit && (
        <RecordPayment
          payment={modal.edit}
          onClose={() => setModal(null)}
          onSaved={() => {
            setModal(null)
            refresh()
          }}
        />
      )}
      {modal === 'import' && <ImportPayments onClose={() => setModal(null)} onSaved={refresh} />}
      {modal?.photo && <ReceiptViewer payment={modal.photo} onClose={() => setModal(null)} />}
      {modal?.remove && (
        <ReasonModal
          title={t('Delete {amount} from {name}?', { amount: bdt(modal.remove.amount), name: modal.remove.member_name })}
          confirmLabel="Delete payment"
          onClose={() => setModal(null)}
          onSubmit={async (reason) => {
            await act(() => api.post(`/api/payments/${modal.remove.id}/reverse`, { reason }))
            setModal(null)
          }}
        />
      )}
      {modal?.reject && (
        <ReasonModal
          title={t('Reject payment from {name}', { name: modal.reject.member_name })}
          confirmLabel="Reject"
          onClose={() => setModal(null)}
          onSubmit={async (reason) => {
            await act(() => api.post(`/api/payments/${modal.reject.id}/reject`, { reason }))
            setModal(null)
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
