import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from 'chart.js'
import { Bar } from 'react-chartjs-2'
import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Loading, PageHeader, StatCard, Table } from '../components/ui'
import { useAuth } from '../services/auth'
import { usePrefs } from '../services/prefs'
import { useApi } from '../services/useApi'
import { CollectionBoard } from './Collection'
import { ACCOUNTS, bdt, dateLabel, labelOf, monthLabel } from '../utils/format'
import { t } from '../i18n/index'
import { tr } from '../i18n/tr'

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend)

export default function Dashboard() {
  const { data: d, error, loading } = useApi('/api/dashboard')
  const { user, canReceive } = useAuth()
  const { isDark } = usePrefs()
  if (loading && !d) return <Loading />
  if (error) return <ErrorBox error={error} />

  const chart = {
    labels: d.monthly.map((m) => monthLabel(m.month).split(' ')[0]),
    datasets: [
      { label: t('Expected'), data: d.monthly.map((m) => Number(m.expected)), backgroundColor: isDark ? '#2E4A3C' : '#D5E8DD' },
      { label: t('Collected'), data: d.monthly.map((m) => Number(m.collected)), backgroundColor: isDark ? '#3F8F6A' : '#145E42' },
    ],
  }

  return (
    <>
      <PageHeader title="Dashboard" subtitle={t("The group's money as of {month}. Only verified payments count.", { month: monthLabel(d.as_of) })} />

      {user.role === 'accountant' && (
        <section className="mb-8 rounded-2xl border border-brand-100 bg-white/80 p-4 shadow-card sm:p-6">
          <CollectionBoard compact />
        </section>
      )}

      {d.me && <MyDues me={d.me} window={d.window} accountant={d.accountant} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Available group cash" value={bdt(d.available_cash)} tone="good" />
        <StatCard label={t('Collected {year}', { year: d.year })} value={bdt(d.collected_ytd)} hint={t('of {amount} expected so far', { amount: bdt(d.expected_ytd) })} />
        <StatCard
          label="Outstanding"
          value={bdt(d.outstanding_ytd)}
          tone={Number(d.outstanding_ytd) > 0 ? 'warn' : 'good'}
          hint={t('{n} of {total} members behind', { n: d.members_behind.length, total: d.active_members })}
        />
        <StatCard
          label="Awaiting verification"
          value={bdt(d.pending_amount)}
          hint={t('{n} payment(s)', { n: d.pending_count })}
          tone={d.pending_count ? 'warn' : 'default'}
        />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="card lg:col-span-2">
          <h2 className="mb-3 font-semibold">{t('Contributions {year}: expected vs collected', { year: d.year })}</h2>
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
          <h2 className="mb-3 font-semibold">{t("Where the money is")}</h2>
          <ul className="divide-y divide-brand-50 text-sm">
            {Object.entries(d.by_account)
              .filter(([, v]) => Number(v) !== 0)
              .map(([acc, v]) => (
                <li key={acc} className="flex justify-between py-2">
                  <span>{labelOf(ACCOUNTS, acc)}</span>
                  <span className="tabular-nums">{bdt(v)}</span>
                </li>
              ))}
            <li className="flex justify-between py-2 font-semibold">
              <span>{t("Total")}</span>
              <span className="tabular-nums">{bdt(d.available_cash)}</span>
            </li>
          </ul>
          <div className="mt-4 grid grid-cols-2 gap-2 text-sm">
            <div className="rounded-lg bg-brand-50 p-2">
              <div className="text-xs text-ink-soft">{t('Expenses {year}', { year: d.year })}</div>
              <div className="font-semibold">{bdt(d.expenses_ytd)}</div>
            </div>
            <div className="rounded-lg bg-brand-50 p-2">
              <div className="text-xs text-ink-soft">{t('Invested {year}', { year: d.year })}</div>
              <div className="font-semibold">{bdt(d.invested_ytd)}</div>
            </div>
          </div>
          {canReceive && d.pending_count > 0 && (
            <Link to="/payments?status=pending" className="btn-primary mt-4 w-full">
              {t('Review {n} pending payment(s)', { n: d.pending_count })}
            </Link>
          )}
        </div>
      </div>

      {d.members_behind.length > 0 && (
        <div className="mt-4">
          <h2 className="mb-2 font-semibold">{t("Members with outstanding dues")}</h2>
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
        <h2 className="mb-2 font-semibold">{t("Recent transactions")}</h2>
        <Table head={['Date', 'Reference', 'Description', 'Amount']} empty="No transactions yet.">
          {d.recent_transactions.map((tx) => (
            <tr key={tx.id}>
              <td className="td">{dateLabel(tx.txn_date)}</td>
              <td className="td font-mono text-xs">{tx.reference}</td>
              <td className="td max-w-xs truncate">{tx.description}</td>
              <td className="td tabular-nums">
                <Badge kind={tx.direction}>{tx.direction === 'in' ? '+' : '−'}</Badge> {bdt(tx.amount)}
              </td>
            </tr>
          ))}
        </Table>
      </div>
    </>
  )
}

// The signed-in member's own position, shown first because it's what most people open the app for.
function MyDues({ me, window: w, accountant }) {
  const owes = Number(me.outstanding) > 0
  const tm = me.this_month
  return (
    <div className={`mb-5 rounded-xl p-5 ${owes ? 'bg-brand-800 text-white' : 'bg-brand-50 ring-1 ring-inset ring-brand-100'}`}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className={`text-[15px] ${owes ? 'text-marigold-400' : 'text-brand-700'}`}>{owes ? t("You have dues to pay") : t("You are up to date")}</div>
          <div className={`mt-0.5 text-[34px] font-bold leading-tight tabular-nums ${owes ? 'text-white' : 'text-brand-700'}`}>
            {owes ? bdt(me.outstanding) : bdt(0)}
          </div>
          <div className={`mt-1 text-sm ${owes ? 'text-brand-100' : 'text-ink-soft'}`}>
            {tm &&
              t(tm.kind === 'booster' ? 'This month (booster): {paid} of {due} paid.' : 'This month: {paid} of {due} paid.', {
                paid: bdt(tm.paid),
                due: bdt(tm.amount_due),
              })}
            {Number(me.pending_amount) > 0 && ' ' + t('{amount} is waiting to be verified.', { amount: bdt(me.pending_amount) })}
            {Number(me.credit) > 0 && ' ' + t('{amount} paid in advance.', { amount: bdt(me.credit) })}
          </div>
        </div>
        {owes && (
          <div className="flex flex-col items-start gap-2 sm:items-end">
            {w && (
              <span className="text-sm text-brand-100">
                {w.open ? t('Pay by {date}', { date: dateLabel(w.end) }) : t('Next collection window opens {date}', { date: dateLabel(w.next_open) })}
              </span>
            )}
            <span className="max-w-xs text-right text-sm text-white">
              {accountant
                ? t('Pay by bKash, Nagad or hand cash to {name}.', { name: accountant.name + (accountant.phone ? ` (${accountant.phone})` : '') })
                : t('Pay by bKash, Nagad or hand cash to the accountant.')}
            </span>
          </div>
        )}
      </div>
    </div>
  )
}
