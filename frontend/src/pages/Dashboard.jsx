import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from 'chart.js'
import { Bar } from 'react-chartjs-2'
import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Loading, PageHeader, StatCard, Table } from '../components/ui'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { ACCOUNTS, bdt, dateLabel, labelOf, monthLabel } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend)

export default function Dashboard() {
  const { data: d, error, loading } = useApi('/api/dashboard')
  const { isFinance } = useAuth()
  if (loading && !d) return <Loading />
  if (error) return <ErrorBox error={error} />

  const chart = {
    labels: d.monthly.map((m) => monthLabel(m.month).split(' ')[0]),
    datasets: [
      { label: 'Expected', data: d.monthly.map((m) => Number(m.expected)), backgroundColor: '#cbd5e1' },
      { label: 'Collected', data: d.monthly.map((m) => Number(m.collected)), backgroundColor: '#1f4e78' },
    ],
  }

  return (
    <>
      <PageHeader title="Dashboard" subtitle={`Group position as of ${monthLabel(d.as_of)}. Only verified payments are counted.`} />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Available group cash" value={bdt(d.available_cash)} tone="good" />
        <StatCard label={`Collected ${d.year}`} value={bdt(d.collected_ytd)} hint={`of ${bdt(d.expected_ytd)} expected so far`} />
        <StatCard
          label="Outstanding"
          value={bdt(d.outstanding_ytd)}
          tone={Number(d.outstanding_ytd) > 0 ? 'warn' : 'good'}
          hint={`${d.members_behind.length} of ${d.active_members} members behind`}
        />
        <StatCard
          label="Awaiting verification"
          value={bdt(d.pending_amount)}
          hint={`${d.pending_count} submission${d.pending_count === 1 ? '' : 's'}`}
          tone={d.pending_count ? 'warn' : 'default'}
        />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="card lg:col-span-2">
          <h2 className="mb-3 font-semibold">Contributions {d.year}: expected vs collected</h2>
          <Bar
            data={chart}
            options={{
              responsive: true,
              plugins: { legend: { position: 'bottom' }, tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${bdt(c.raw)}` } } },
              scales: { y: { ticks: { callback: (v) => bdt(v) } } },
            }}
          />
        </div>
        <div className="card">
          <h2 className="mb-3 font-semibold">Where the money is</h2>
          <ul className="divide-y divide-slate-100 text-sm">
            {Object.entries(d.by_account)
              .filter(([, v]) => Number(v) !== 0)
              .map(([acc, v]) => (
                <li key={acc} className="flex justify-between py-2">
                  <span>{labelOf(ACCOUNTS, acc)}</span>
                  <span className="tabular-nums">{bdt(v)}</span>
                </li>
              ))}
            <li className="flex justify-between py-2 font-semibold">
              <span>Total</span>
              <span className="tabular-nums">{bdt(d.available_cash)}</span>
            </li>
          </ul>
          <div className="mt-4 grid grid-cols-2 gap-2 text-sm">
            <div className="rounded-lg bg-slate-50 p-2">
              <div className="text-xs text-slate-500">Expenses {d.year}</div>
              <div className="font-semibold">{bdt(d.expenses_ytd)}</div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2">
              <div className="text-xs text-slate-500">Invested {d.year}</div>
              <div className="font-semibold">{bdt(d.invested_ytd)}</div>
            </div>
          </div>
          {isFinance && d.pending_count > 0 && (
            <Link to="/payments?status=pending" className="btn-primary mt-4 w-full">
              Review {d.pending_count} pending payment{d.pending_count === 1 ? '' : 's'}
            </Link>
          )}
        </div>
      </div>

      {d.members_behind.length > 0 && (
        <div className="mt-4">
          <h2 className="mb-2 font-semibold">Members with outstanding dues</h2>
          <Table head={['Member', 'Outstanding']}>
            {d.members_behind.map((m) => (
              <tr key={m.member_id}>
                <td className="td">
                  <Link className="text-brand-600 hover:underline" to={`/members/${m.member_id}`}>
                    {m.full_name}
                  </Link>
                </td>
                <td className="td tabular-nums">{bdt(m.outstanding)}</td>
              </tr>
            ))}
          </Table>
        </div>
      )}

      <div className="mt-4">
        <h2 className="mb-2 font-semibold">Recent transactions</h2>
        <Table head={['Date', 'Reference', 'Description', 'Amount']} empty="No transactions yet.">
          {d.recent_transactions.map((t) => (
            <tr key={t.id}>
              <td className="td">{dateLabel(t.txn_date)}</td>
              <td className="td font-mono text-xs">{t.reference}</td>
              <td className="td max-w-xs truncate">{t.description}</td>
              <td className="td tabular-nums">
                <Badge kind={t.direction}>{t.direction === 'in' ? '+' : '−'}</Badge> {bdt(t.amount)}
              </td>
            </tr>
          ))}
        </Table>
      </div>
    </>
  )
}
