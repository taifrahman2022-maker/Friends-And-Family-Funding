import { useState } from 'react'
import { ErrorBox, Loading, PageHeader, Table } from '../components/ui'
import { download } from '../services/api'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, monthLabel } from '../utils/format'
import { t } from '../i18n/index'

const now = new Date()
const label = (k) => k.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())

export default function Reports() {
  const [kind, setKind] = useState('monthly')
  const [year, setYear] = useState(now.getFullYear())
  const [month, setMonth] = useState(now.getMonth() + 1)
  const qs = `kind=${kind}&year=${year}${kind === 'monthly' ? `&month=${month}` : ''}`
  const { data: r, error, loading } = useApi(`/api/reports?${qs}`)
  const [dlError, setDlError] = useState(null)

  const fileBase = kind === 'monthly' ? `faff-${year}-${String(month).padStart(2, '0')}` : `faff-${year}-annual`
  const get = (fmt) => download(`/api/reports/export?${qs}&format=${fmt}`, `${fileBase}.${fmt}`).catch(setDlError)

  return (
    <>
      <PageHeader
        title="Reports"
        subtitle="Statements built from the ledger. Every member can view and download them."
        actions={
          <>
            <button className="btn-secondary" onClick={() => get('xlsx')}>
              {t("Download Excel")}
            </button>
            <button className="btn-primary" onClick={() => get('pdf')}>
              {t("Download PDF")}
            </button>
          </>
        }
      />
      <div className="mb-4 flex flex-wrap gap-2">
        <select className="input w-auto" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="monthly">{t("Monthly statement")}</option>
          <option value="annual">{t("Annual statement")}</option>
        </select>
        <input className="input w-28" type="number" value={year} min="2020" max="2100" onChange={(e) => setYear(Number(e.target.value))} />
        {kind === 'monthly' && (
          <select className="input w-auto" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
            {Array.from({ length: 12 }, (_, i) => (
              <option key={i + 1} value={i + 1}>
                {monthLabel(`${year}-${String(i + 1).padStart(2, '0')}`)}
              </option>
            ))}
          </select>
        )}
      </div>
      <ErrorBox error={error || dlError} />
      {loading && !r ? (
        <Loading />
      ) : (
        r && (
          <div className="space-y-5">
            <div className="card">
              <h2 className="font-semibold">{r.title}</h2>
              <p className="text-sm text-ink-soft">
                {dateLabel(r.period.from)} {t("to")}{' '} {dateLabel(r.period.to)}
              </p>
              <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:max-w-md">
                <dt>{t("Opening balance")}</dt>
                <dd className="text-right tabular-nums">{bdt(r.opening_balance)}</dd>
                {Object.entries(r.inflow).map(([k, v]) => [
                  <dt key={`i${k}`} className="text-brand-600">+ {label(k)}</dt>,
                  <dd key={`iv${k}`} className="text-right tabular-nums text-brand-600">{bdt(v)}</dd>,
                ])}
                {Object.entries(r.outflow).map(([k, v]) => [
                  <dt key={`o${k}`} className="text-flag-700">− {label(k)}</dt>,
                  <dd key={`ov${k}`} className="text-right tabular-nums text-flag-700">{bdt(v)}</dd>,
                ])}
                <dt className="border-t pt-1 font-semibold">{t("Closing balance")}</dt>
                <dd className="border-t pt-1 text-right font-semibold tabular-nums">{bdt(r.closing_balance)}</dd>
              </dl>
            </div>

            {kind === 'monthly' ? (
              <Table head={['Member', 'Due this month', 'Paid toward it', 'Status', 'Total outstanding']}>
                {r.members.map((m) => (
                  <tr key={m.member}>
                    <td className="td">{m.member}</td>
                    <td className="td tabular-nums">{bdt(m.due)}</td>
                    <td className="td tabular-nums">{bdt(m.paid)}</td>
                    <td className="td">{m.status}</td>
                    <td className="td tabular-nums">{bdt(m.total_outstanding)}</td>
                  </tr>
                ))}
              </Table>
            ) : (
              <>
                <Table head={['Member', 'Expected', 'Paid', 'Outstanding', 'Advance credit']}>
                  {r.members.map((m) => (
                    <tr key={m.member}>
                      <td className="td">{m.member}</td>
                      <td className="td tabular-nums">{bdt(m.expected)}</td>
                      <td className="td tabular-nums">{bdt(m.paid)}</td>
                      <td className="td tabular-nums">{bdt(m.outstanding)}</td>
                      <td className="td tabular-nums">{bdt(m.credit)}</td>
                    </tr>
                  ))}
                </Table>
                <Table head={['Month', 'Expected', 'Collected']}>
                  {r.months.map((m) => (
                    <tr key={m.month}>
                      <td className="td">{monthLabel(m.month)}</td>
                      <td className="td tabular-nums">{bdt(m.expected)}</td>
                      <td className="td tabular-nums">{bdt(m.collected)}</td>
                    </tr>
                  ))}
                </Table>
              </>
            )}

            {r.expenses?.length > 0 && (
              <Table head={['Date', 'Category', 'Description', 'Amount']}>
                {r.expenses.map((e, i) => (
                  <tr key={i}>
                    <td className="td">{dateLabel(e.date)}</td>
                    <td className="td">{label(e.category)}</td>
                    <td className="td">{e.description}</td>
                    <td className="td tabular-nums">{bdt(e.amount)}</td>
                  </tr>
                ))}
              </Table>
            )}
          </div>
        )
      )}
    </>
  )
}
