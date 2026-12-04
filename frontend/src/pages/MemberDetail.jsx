import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Badge, ErrorBox, Loading, PageHeader, StatCard, Table } from '../components/ui'
import PasswordModal from '../components/PasswordModal'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, labelOf, METHODS, monthLabel } from '../utils/format'
import { t } from '../i18n/index'

export default function MemberDetail() {
  const { id } = useParams()
  const { user, isAdmin } = useAuth()
  const [year, setYear] = useState('')
  const { data: m, error, loading, reload } = useApi(`/api/members/${id}${year ? `?year=${year}` : ''}`)
  const [actionError, setActionError] = useState(null)
  const [changingPw, setChangingPw] = useState(false)

  if (loading && !m) return <Loading />
  if (error) return <ErrorBox error={error} />
  const s = m.summary
  const years = [...new Set(s.months.map((x) => x.period.slice(0, 4)))]

  async function invite() {
    const email = window.prompt('Email address for the registration link:', m.email || '')
    if (!email) return
    try {
      const inv = await api.post('/api/admin/invitations', { member_id: m.id, email, role: 'member' })
      window.prompt('Send this one-time link to the member (shown only once):', inv.link)
    } catch (err) {
      setActionError(err)
    }
  }

  async function toggleStatus() {
    const next = m.status === 'active' ? 'inactive' : 'active'
    if (!window.confirm(`Mark ${m.full_name} as ${next}? Inactive members get no new dues.`)) return
    try {
      await api.patch(`/api/members/${m.id}`, { status: next })
      reload()
    } catch (err) {
      setActionError(err)
    }
  }

  return (
    <>
      <Link to="/members" className="text-sm text-brand-600 hover:underline">
        {t("← All members")}
      </Link>
      <PageHeader
        title={m.full_name}
        subtitle={[m.phone, m.email, `Joined ${dateLabel(m.joined_on)}`, m.status === 'inactive' && 'Inactive'].filter(Boolean).join(' · ')}
        actions={
          isAdmin && (
            <>
              {!m.has_login && (
                <button className="btn-secondary" onClick={invite}>
                  {t("Create invite link")}
                </button>
              )}
              {m.has_login && m.user_id && m.user_id !== user.id && (
                <button className="btn-secondary" onClick={() => setChangingPw(true)}>
                  {t("Change password")}
                </button>
              )}
              <button className="btn-secondary" onClick={toggleStatus}>
                {m.status === 'active' ? t("Deactivate") : t("Reactivate")}
              </button>
            </>
          )
        }
      />
      <ErrorBox error={actionError} />

      <div className="mb-3 flex items-center gap-2 text-sm">
        <span className="text-ink-soft">{t("Show")}</span>
        <select className="input w-auto" value={year} onChange={(e) => setYear(e.target.value)}>
          <option value="">{t("All years")}</option>
          {years.map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Expected" value={bdt(s.expected)} />
        <StatCard label="Paid (verified)" value={bdt(s.paid)} tone="good" />
        <StatCard label="Outstanding" value={bdt(s.outstanding)} tone={Number(s.outstanding) > 0 ? 'bad' : 'good'} />
        <StatCard
          label="Advance credit"
          value={bdt(s.credit)}
          hint={s.pending_count ? `${bdt(s.pending_amount)} awaiting verification` : 'Applied automatically to future months'}
        />
      </div>

      <h2 className="mb-2 mt-6 font-semibold">{t("Monthly dues")}</h2>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-6">
        {s.months.map((x) => (
          <div key={x.period} className="rounded-lg border border-brand-100 bg-white p-2 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-medium">{monthLabel(x.period)}</span>
              {x.kind === 'booster' && <Badge kind="booster">{t("Booster")}</Badge>}
            </div>
            <div className="mt-1 tabular-nums text-ink-soft">
              {bdt(x.paid)} / {bdt(x.amount_due)}
            </div>
            <div className="mt-1">
              <Badge kind={x.status}>{x.status}</Badge>
            </div>
          </div>
        ))}
      </div>

      <h2 className="mb-2 mt-6 font-semibold">{t("Payment history")}</h2>
      <Table head={['Paid on', 'Amount', 'Method', 'Reference', 'Status', 'Covers']} empty="No payments yet.">
        {m.payments.map((p) => (
          <tr key={p.id}>
            <td className="td">{dateLabel(p.paid_on)}</td>
            <td className="td tabular-nums">{bdt(p.amount)}</td>
            <td className="td">{labelOf(METHODS, p.method)}</td>
            <td className="td font-mono text-xs">{p.reference || '—'}</td>
            <td className="td">
              <Badge kind={p.status}>{p.status}</Badge>
            </td>
            <td className="td text-xs text-ink-soft">{p.allocations.map((a) => `${monthLabel(a.period)} ${bdt(a.amount)}`).join(', ') || '—'}</td>
          </tr>
        ))}
      </Table>
      {changingPw && <PasswordModal userId={m.user_id} name={m.full_name} email={m.login_email} onClose={() => setChangingPw(false)} />}
    </>
  )
}
