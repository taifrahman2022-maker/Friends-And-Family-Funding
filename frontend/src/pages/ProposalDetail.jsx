import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, PageHeader, ReasonModal, StatCard, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, labelOf, POLICIES, todayISO } from '../utils/format'
import { t } from '../i18n/index'

export default function ProposalDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user, isFinance, isAdmin } = useAuth()
  const { data: p, error, loading, reload } = useApi(`/api/proposals/${id}`)
  const [actionError, setActionError] = useState(null)
  const [closing, setClosing] = useState(false)

  if (loading && !p) return <Loading />
  if (error) return <ErrorBox error={error} />

  async function post(path, body = {}) {
    setActionError(null)
    try {
      await api.post(path, body)
      reload()
    } catch (err) {
      setActionError(err)
    }
  }

  async function createInvestment(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    try {
      const inv = await api.post('/api/investments', {
        proposal_id: p.id,
        start_date: f.start_date,
        partners: f.partners || null,
        group_ownership_pct: f.group_ownership_pct || null,
        agreement_url: f.agreement_url || null,
      })
      navigate(`/investments/${inv.id}`)
    } catch (err) {
      setActionError(err)
    }
  }

  const canWithdraw = p.status === 'open' && (isAdmin || p.proposed_by === user.member_name)

  return (
    <>
      <Link to="/proposals" className="text-sm text-brand-600 hover:underline">
        {t("← All proposals")}
      </Link>
      <PageHeader
        title={p.title}
        subtitle={`Proposed by ${p.proposed_by} on ${dateLabel(p.created_at)} · voting closes ${dateLabel(p.voting_deadline)}`}
        actions={
          <>
            {canWithdraw && (
              <button className="btn-secondary" onClick={() => window.confirm('Withdraw this proposal?') && post(`/api/proposals/${p.id}/withdraw`)}>
                {t("Withdraw")}
              </button>
            )}
            {isFinance && p.status === 'open' && (
              <button className="btn-secondary" onClick={() => setClosing(true)}>
                {t("Close voting now")}
              </button>
            )}
          </>
        }
      />
      <ErrorBox error={actionError} />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Status" value={<Badge kind={p.status === 'approved' ? 'paid' : p.status === 'open' ? 'pending' : 'unpaid'}>{p.status}</Badge>} />
        <StatCard label="Yes" value={p.votes.yes} hint={`${p.yes_needed} of ${p.eligible} members needed`} tone="good" />
        <StatCard label="No" value={p.votes.no} tone={p.votes.no ? 'bad' : 'default'} />
        <StatCard label="Abstain / not voted" value={`${p.votes.abstain} / ${p.eligible - p.votes.yes - p.votes.no - p.votes.abstain}`} />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="card lg:col-span-2">
          {p.kind === 'investment' && (
            <dl className="mb-3 grid grid-cols-2 gap-2 text-sm">
              <dt className="text-ink-soft">{t("Business")}</dt>
              <dd className="font-medium">{p.business_name}</dd>
              <dt className="text-ink-soft">{t("Amount")}</dt>
              <dd className="font-medium">{bdt(p.amount_requested)}</dd>
              <dt className="text-ink-soft">{t("Profit sharing")}</dt>
              <dd className="font-medium">{labelOf(POLICIES, p.distribution_policy)}</dd>
            </dl>
          )}
          <p className="whitespace-pre-wrap text-sm text-ink">{p.description}</p>
          {p.policy_notes && <p className="mt-3 whitespace-pre-wrap rounded-lg bg-brand-50 p-3 text-sm">{p.policy_notes}</p>}
          {p.document_url && (
            <a href={p.document_url} target="_blank" rel="noreferrer" className="mt-3 inline-block text-sm text-brand-600 underline">
              {t("Open attached document")}
            </a>
          )}
        </div>

        <div className="card">
          {p.status === 'open' ? (
            <>
              <h2 className="mb-2 font-semibold">{t("Your vote")}</h2>
              {p.my_vote && <p className="mb-2 text-sm text-ink-soft">{t("You voted")}{' '} <b>{p.my_vote}</b>{t(". You can change it until voting closes.")}</p>}
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  const f = new FormData(e.currentTarget)
                  post(`/api/proposals/${p.id}/vote`, { choice: e.nativeEvent.submitter.value, comment: f.get('comment') || null })
                }}
              >
                <Field label="Comment (optional)">
                  <input name="comment" className="input" maxLength={500} />
                </Field>
                <div className="grid grid-cols-3 gap-2">
                  <button value="yes" className="btn bg-brand-600 text-white hover:bg-brand-700">
                    {t("Yes")}
                  </button>
                  <button value="no" className="btn-danger">
                    {t("No")}
                  </button>
                  <button value="abstain" className="btn-secondary">
                    {t("Abstain")}
                  </button>
                </div>
              </form>
            </>
          ) : p.status === 'approved' && p.kind === 'investment' ? (
            p.investment_id ? (
              <Link to={`/investments/${p.investment_id}`} className="btn-primary w-full">
                {t("Open the investment")}
              </Link>
            ) : isFinance ? (
              <form onSubmit={createInvestment}>
                <h2 className="mb-2 font-semibold">{t("Start this investment")}</h2>
                <Field label="Start date">
                  <input name="start_date" type="date" max={todayISO()} defaultValue={todayISO()} className="input" required />
                </Field>
                <Field label="Partners (optional)">
                  <input name="partners" className="input" placeholder="Who else owns or runs it" />
                </Field>
                <Field label="Group ownership % (optional)">
                  <input name="group_ownership_pct" type="number" min="0.01" max="100" step="0.01" className="input" />
                </Field>
                <Field label="Signed agreement link (optional)">
                  <input name="agreement_url" type="url" className="input" placeholder="https://" />
                </Field>
                <button className="btn-primary w-full">{t("Create investment")}</button>
              </form>
            ) : (
              <p className="text-sm text-ink-soft">{t("Approved. The treasurer will set up the investment.")}</p>
            )
          ) : (
            <p className="text-sm text-ink-soft">{t("Voting is closed. Result:")}{' '} {p.status}.</p>
          )}
        </div>
      </div>

      <h2 className="mb-2 mt-6 font-semibold">{t("Ballot")}</h2>
      <Table head={['Member', 'Vote', 'Comment', 'When']} empty="No votes yet.">
        {p.ballot.map((v) => (
          <tr key={v.member}>
            <td className="td">{v.member}</td>
            <td className="td">
              <Badge kind={v.choice === 'yes' ? 'paid' : v.choice === 'no' ? 'unpaid' : undefined}>{v.choice}</Badge>
            </td>
            <td className="td whitespace-normal">{v.comment || '—'}</td>
            <td className="td">{dateLabel(v.voted_at)}</td>
          </tr>
        ))}
      </Table>

      {closing && (
        <ReasonModal
          title="Close voting now"
          confirmLabel="Close and count"
          onClose={() => setClosing(false)}
          onSubmit={async (reason) => {
            await post(`/api/proposals/${p.id}/close`, { reason })
            setClosing(false)
          }}
        />
      )}
    </>
  )
}
