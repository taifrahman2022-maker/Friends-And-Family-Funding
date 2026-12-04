import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ErrorBox, Loading, PageHeader, StatCard } from '../components/ui'
import { useApi } from '../services/useApi'
import { bdt, monthLabel } from '../utils/format'
import { locale, t } from '../i18n/index'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const CELL = {
  paid: 'bg-brand-600 text-white',
  partial: 'bg-marigold-400 text-brand-900',
  unpaid: 'bg-flag-50 text-flag-700 ring-1 ring-inset ring-flag-500/40',
  upcoming: 'bg-white text-ink-faint border border-dashed border-brand-300',
}
const short = (v) => {
  const n = Number(v)
  return n >= 1000 ? `${(n / 1000).toFixed(n % 1000 ? 1 : 0)}k` : String(n)
}

export default function Yearly() {
  const [year, setYear] = useState(new Date().getFullYear())
  const { data, error, loading } = useApi(`/api/summary/yearly?year=${year}`)

  return (
    <>
      <PageHeader
        title={t('{year} at a glance', { year: new Intl.NumberFormat(locale(), { useGrouping: false }).format(year) })}
        subtitle="Every member, every month. Booster months (June and November) are marked with a dot."
        actions={
          <div className="flex items-center gap-2">
            <button className="btn-secondary px-3" onClick={() => setYear(year - 1)} aria-label="Previous year">
              ‹ {year - 1}
            </button>
            <button className="btn-secondary px-3" onClick={() => setYear(year + 1)} aria-label="Next year">
              {year + 1} ›
            </button>
          </div>
        }
      />
      <ErrorBox error={error} />
      {loading && !data ? (
        <Loading />
      ) : (
        data && (
          <>
            <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
              <StatCard label={t('Planned for {year}', { year })} value={bdt(data.totals.year_total)} />
              <StatCard label="Due so far" value={bdt(data.totals.due_to_date)} />
              <StatCard label="Paid" value={bdt(data.totals.paid)} tone="good" />
              <StatCard label="Overdue now" value={bdt(data.totals.outstanding_to_date)} tone={Number(data.totals.outstanding_to_date) > 0 ? 'bad' : 'good'} />
            </div>

            <div className="overflow-x-auto rounded-xl border border-brand-100 bg-white p-3 shadow-card">
              <table className="min-w-full border-separate" style={{ borderSpacing: '4px' }}>
                <thead>
                  <tr>
                    <th className="th sticky left-0 bg-white">{t("Member")}</th>
                    {MONTHS.map((m, i) => (
                      <th key={m} className="th text-center">
                        {monthLabel(`2026-${String(i + 1).padStart(2, '0')}`).split(' ')[0]}
                        {(i === 5 || i === 10) && <span className="ml-0.5 text-marigold-500">•</span>}
                      </th>
                    ))}
                    <th className="th text-right">{t("Paid")}</th>
                    <th className="th text-right">{t("Overdue")}</th>
                    <th className="th text-right">{t("Left this year")}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.members.map((m) => (
                    <tr key={m.member_id}>
                      <td className="td sticky left-0 bg-white font-semibold">
                        <Link className="text-brand-800 hover:underline" to={`/members/${m.member_id}`}>
                          {m.member}
                        </Link>
                      </td>
                      {m.months.map((c, i) => (
                        <td key={i} className="p-0">
                          {c ? (
                            <div
                              className={`flex h-10 min-w-[48px] items-center justify-center rounded-md text-[13px] font-semibold tabular-nums ${CELL[c.status] || ''}`}
                              title={`${MONTHS[i]}: ${c.status}, paid ${bdt(c.paid)} of ${bdt(c.amount_due)}`}
                            >
                              {c.status === 'partial' ? short(c.paid) : short(c.amount_due)}
                            </div>
                          ) : (
                            <div className="h-10 min-w-[48px]" />
                          )}
                        </td>
                      ))}
                      <td className="td text-right tabular-nums">{bdt(m.paid)}</td>
                      <td className={`td text-right tabular-nums ${Number(m.outstanding_to_date) > 0 ? 'font-semibold text-flag-500' : 'text-ink-faint'}`}>
                        {bdt(m.outstanding_to_date)}
                      </td>
                      <td className="td text-right tabular-nums text-ink-soft">{bdt(m.remaining_for_year)}</td>
                    </tr>
                  ))}
                  <tr>
                    <td className="td sticky left-0 bg-white text-sm text-ink-soft">{t("Collected")}</td>
                    {data.month_totals.map((mt) => (
                      <td key={mt.month} className="px-1 py-2 text-center text-[13px] tabular-nums text-ink-soft">
                        {Number(mt.due) > 0 ? short(mt.paid) : ''}
                      </td>
                    ))}
                    <td colSpan={3} />
                  </tr>
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex flex-wrap gap-4 text-sm text-ink-soft">
              {[
                ['paid', 'Paid'],
                ['partial', 'Part paid (amount paid shown)'],
                ['unpaid', 'Due, not paid'],
                ['upcoming', 'Not due yet'],
              ].map(([k, l]) => (
                <span key={k} className="flex items-center gap-1.5">
                  <span className={`inline-block h-4 w-6 rounded ${CELL[k]}`} /> {t(l)}
                </span>
              ))}
            </div>
          </>
        )
      )}
    </>
  )
}
