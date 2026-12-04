import { useEffect, useState } from 'react'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, labelOf, METHODS, monthLabel } from '../utils/format'
import RecordPayment from './RecordPayment'
import { Badge, ErrorBox, Loading, ReasonModal } from './ui'
import { locale, t } from '../i18n/index'
import { tr } from '../i18n/tr'

const SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const CELL = {
  paid: 'bg-brand-600 text-white',
  partial: 'bg-marigold-400 text-brand-900',
  unpaid: 'bg-flag-50 text-flag-700 ring-1 ring-inset ring-flag-500/40',
  upcoming: 'bg-white text-ink-faint border border-dashed border-brand-300',
}

// Pick a member, see every month as a calendar, tap a month to see or receive that month's money.
export default function MemberCalendar({ months, onChanged }) {
  const { user, canRecord } = useAuth()
  const members = useApi('/api/members')
  const active = (members.data || []).filter((m) => m.status === 'active')
  const [memberId, setMemberId] = useState(null)
  const [statuses, setStatuses] = useState({})
  const [month, setMonth] = useState(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    if (memberId || !active.length) return
    setMemberId(active.some((m) => m.id === user.member_id) && !canRecord ? user.member_id : active[0].id)
  }, [active, memberId, user.member_id, canRecord])

  const first = months[0]?.month
  const last = months[months.length - 1]?.month
  const years = [...new Set(months.map((m) => m.month.slice(0, 4)))]

  // each year's grid comes from the yearly summary, filtered to the chosen member
  useEffect(() => {
    if (!memberId || !years.length) return
    Promise.all(years.map((y) => api.get(`/api/summary/yearly?year=${y}`)))
      .then((all) => {
        const map = {}
        all.forEach((yr) => {
          const m = yr.members.find((x) => x.member_id === memberId)
          m?.months.forEach((c, i) => c && (map[`${yr.year}-${String(i + 1).padStart(2, '0')}`] = c))
        })
        setStatuses(map)
      })
      .catch(() => setStatuses({}))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [memberId, years.join(), version])

  if (members.loading && !members.data) return <Loading />
  const refresh = () => {
    setVersion((v) => v + 1)
    onChanged?.()
  }

  return (
    <section className="card mb-6">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-bold text-brand-800">{t("Member by month")}</h2>
        <select className="input w-auto font-semibold" value={memberId || ''} onChange={(e) => setMemberId(Number(e.target.value))} aria-label="Member">
          {active.map((m) => (
            <option key={m.id} value={m.id}>
              {m.full_name}
            </option>
          ))}
        </select>
        <span className="text-sm text-ink-faint">{canRecord ? t('Tap a month to see or receive its money.') : t('Tap a month to see its payments.')}</span>
      </div>

      <div className="space-y-3">
        {years.map((y) => (
          <div key={y} className="flex flex-wrap items-center gap-1.5">
            <span className="w-12 text-[15px] font-semibold text-ink-soft">{new Intl.NumberFormat(locale(), { useGrouping: false }).format(y)}</span>
            {SHORT.map((label, i) => {
              const key = `${y}-${String(i + 1).padStart(2, '0')}`
              const inRange = first && key >= first && key <= last
              const c = statuses[key]
              return (
                <button
                  key={key}
                  disabled={!inRange || !c}
                  onClick={() => setMonth(key)}
                  title={c ? `${monthLabel(key)}: ${t(c.status)}, ${bdt(c.paid)} / ${bdt(c.amount_due)}` : undefined}
                  className={`h-11 w-[52px] rounded-lg text-[13px] font-semibold transition-shadow disabled:opacity-25 ${c ? CELL[c.status] || 'bg-slate-100' : 'bg-slate-100 text-ink-faint'} ${month === key ? 'ring-2 ring-marigold-500 ring-offset-2' : ''}`}
                >
                  {monthLabel(key).split(' ')[0]}
                  {c?.kind === 'booster' && <span className="ml-0.5 text-marigold-600">•</span>}
                </button>
              )
            })}
          </div>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-4 text-[13px] text-ink-soft">
        {[
          ['paid', 'Paid'],
          ['partial', 'Part paid'],
          ['unpaid', 'Due'],
          ['upcoming', 'Not due yet'],
        ].map(([k, l]) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className={`inline-block h-3.5 w-5 rounded ${CELL[k]}`} /> {t(l)}
          </span>
        ))}
        <span className="text-marigold-600">{t("• booster month")}</span>
      </div>

      {month && memberId && <MonthPanel key={`${memberId}-${month}-${version}`} memberId={memberId} month={month} onChanged={refresh} />}
    </section>
  )
}

function MonthPanel({ memberId, month, onChanged }) {
  const { user, canRecord } = useAuth()
  const { data: d, error, loading } = useApi(`/api/payments/member-month?member_id=${memberId}&month=${month}`)
  const [modal, setModal] = useState(null)
  const [actionError, setActionError] = useState(null)
  if (loading && !d) return <Loading />
  if (error) return <ErrorBox error={error} />
  const own = d.member_id === user.member_id
  const canChange = canRecord && (!own || ['admin', 'super_admin'].includes(user.role))

  return (
    <div className="mt-5 rounded-xl bg-brand-50/60 p-4 ring-1 ring-inset ring-brand-100">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="text-[15px] text-ink-soft">{d.member}</div>
          <div className="text-2xl font-bold text-brand-800">
            {monthLabel(d.month)} {d.kind === 'booster' && <Badge kind="booster">{t("Booster")}</Badge>}
          </div>
          <div className="mt-1 text-[15px]">
            {tr('Paid {paid} of {due}', { paid: <b className="tabular-nums">{bdt(d.paid)}</b>, due: bdt(d.due) })} <Badge kind={d.status}>{d.status}</Badge>
          </div>
        </div>
        {canChange && Number(d.remaining) > 0 && (
          <button className="btn-primary py-2.5" onClick={() => setModal('receive')}>
            {t('Receive {amount}', { amount: bdt(d.remaining) })}
          </button>
        )}
      </div>
      <ErrorBox error={actionError} />
      <ul className="mt-3 divide-y divide-brand-100 rounded-lg bg-white">
        {d.payments.length === 0 && <li className="px-3 py-3 text-sm text-ink-faint">{t("No money received for this month yet.")}</li>}
        {d.payments.map((p) => (
          <li key={p.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2.5 text-[15px]">
            <span className="w-24 text-ink-soft">{dateLabel(p.paid_on)}</span>
            <span className="font-semibold tabular-nums">{bdt(p.amount)}</span>
            <span className="text-ink-soft">{labelOf(METHODS, p.method)}</span>
            {Number(p.for_this_month) > 0 && Number(p.for_this_month) < Number(p.amount) && (
              <span className="text-[13px] text-ink-faint">{t('{amount} of it for this month', { amount: bdt(p.for_this_month) })}</span>
            )}
            {p.edited_at && <span className="text-[13px] text-marigold-700">{t("edited")}</span>}
            {canChange && (
              <span className="ml-auto flex gap-1.5">
                <button className="btn-secondary px-2.5 py-1 text-sm" onClick={() => setModal({ edit: p })}>
                  {t("Edit")}
                </button>
                {p.status === 'verified' && (
                  <button className="btn-secondary px-2.5 py-1 text-sm text-flag-700 hover:bg-flag-50" onClick={() => setModal({ remove: p })}>
                    {t("Delete")}
                  </button>
                )}
              </span>
            )}
          </li>
        ))}
      </ul>

      {modal === 'receive' && (
        <RecordPayment
          preset={{ member_id: d.member_id, member_name: d.member, amount: d.remaining, for_period: d.month }}
          onClose={() => setModal(null)}
          onSaved={() => {
            setModal(null)
            onChanged()
          }}
        />
      )}
      {modal?.edit && (
        <RecordPayment
          payment={modal.edit}
          onClose={() => setModal(null)}
          onSaved={() => {
            setModal(null)
            onChanged()
          }}
        />
      )}
      {modal?.remove && (
        <ReasonModal
          title={t('Delete {amount} from {name}?', { amount: bdt(modal.remove.amount), name: d.member })}
          confirmLabel="Delete payment"
          onClose={() => setModal(null)}
          onSubmit={async (reason) => {
            try {
              await api.post(`/api/payments/${modal.remove.id}/reverse`, { reason })
              onChanged()
            } catch (err) {
              setActionError(err)
            }
            setModal(null)
          }}
        />
      )}
    </div>
  )
}
