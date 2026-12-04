import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Loading, PageHeader, StatCard, Table } from '../components/ui'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, labelOf, POLICIES } from '../utils/format'
import { t } from '../i18n/index'

export default function Investments() {
  const { data, error, loading } = useApi('/api/investments')
  if (loading && !data) return <Loading />
  const rows = data || []
  const sum = (k) => rows.reduce((s, i) => s + Number(i.position[k]), 0)

  return (
    <>
      <PageHeader
        title="Investments"
        subtitle="Businesses the group has invested in. New investments start from an approved proposal."
        actions={<Link to="/proposals" className="btn-primary">{t("Proposals & voting")}</Link>}
      />
      <ErrorBox error={error} />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Capital invested" value={bdt(sum('invested'))} />
        <StatCard label="Capital still out" value={bdt(sum('capital_outstanding'))} tone="warn" />
        <StatCard label="Profit received" value={bdt(sum('profit_received'))} tone="good" />
        <StatCard label="Net cash so far" value={bdt(sum('net_cash'))} tone={sum('net_cash') >= 0 ? 'good' : 'default'} hint="Returns + profit − invested" />
      </div>
      <Table head={['Business', 'Started', 'Invested', 'Outstanding', 'Profit received', 'Profit sharing', 'Status']} empty="No investments yet.">
        {rows.map((i) => (
          <tr key={i.id}>
            <td className="td">
              <Link to={`/investments/${i.id}`} className="font-medium text-brand-600 hover:underline">
                {i.name}
              </Link>
            </td>
            <td className="td">{dateLabel(i.start_date)}</td>
            <td className="td tabular-nums">{bdt(i.position.invested)}</td>
            <td className="td tabular-nums">{bdt(i.position.capital_outstanding)}</td>
            <td className="td tabular-nums">{bdt(i.position.profit_received)}</td>
            <td className="td">{i.policy ? labelOf(POLICIES, i.policy.policy).split(' (')[0] : '—'}</td>
            <td className="td">
              <Badge kind={i.status === 'active' ? 'paid' : 'reversed'}>{i.status}</Badge>
            </td>
          </tr>
        ))}
      </Table>
    </>
  )
}
