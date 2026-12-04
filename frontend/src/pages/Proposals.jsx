import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, Select, Table } from '../components/ui'
import { api } from '../services/api'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, POLICIES, todayISO } from '../utils/format'
import { t } from '../i18n/index'

const TABS = [
  ['open', 'Open'],
  ['approved', 'Approved'],
  ['rejected', 'Rejected'],
  ['', 'All'],
]

export default function Proposals() {
  const [status, setStatus] = useState('open')
  const { data, error, loading, reload } = useApi(`/api/proposals${status ? `?status=${status}` : ''}`)
  const [creating, setCreating] = useState(false)

  return (
    <>
      <PageHeader
        title="Proposals & voting"
        subtitle="Every active member has one vote. A proposal passes only when more than half of ALL active members vote yes."
        actions={<button className="btn-primary" onClick={() => setCreating(true)}>{t("New proposal")}</button>}
      />
      <div className="mb-4 flex flex-wrap gap-1">
        {TABS.map(([k, label]) => (
          <button
            key={k}
            onClick={() => setStatus(k)}
            className={`rounded-full px-3 py-1 text-sm ${status === k ? 'bg-brand-600 text-white' : 'bg-white text-ink-soft ring-1 ring-brand-100'}`}
          >
            {t(label)}
          </button>
        ))}
      </div>
      <ErrorBox error={error} />
      {loading && !data ? (
        <Loading />
      ) : (
        <Table head={['Proposal', 'Amount', 'Votes (yes / no)', 'Needed', 'Deadline', 'Status', 'Your vote']} empty="No proposals here.">
          {(data || []).map((p) => (
            <tr key={p.id}>
              <td className="td">
                <Link to={`/proposals/${p.id}`} className="font-medium text-brand-600 hover:underline">
                  {p.title}
                </Link>
                <div className="text-xs text-ink-faint">{t("by")}{' '} {p.proposed_by}</div>
              </td>
              <td className="td tabular-nums">{p.amount_requested ? bdt(p.amount_requested) : '—'}</td>
              <td className="td tabular-nums">
                {p.votes.yes} / {p.votes.no}
              </td>
              <td className="td tabular-nums">
                {p.yes_needed} {t("of")}{' '} {p.eligible}
              </td>
              <td className="td">{dateLabel(p.voting_deadline)}</td>
              <td className="td">
                <Badge kind={p.status === 'approved' ? 'paid' : p.status === 'open' ? 'pending' : 'unpaid'}>{p.status}</Badge>
              </td>
              <td className="td">{p.my_vote || (p.status === 'open' ? <span className="text-marigold-700">{t("not voted")}</span> : '—')}</td>
            </tr>
          ))}
        </Table>
      )}
      {creating && (
        <NewProposal
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false)
            setStatus('open')
            reload()
          }}
        />
      )}
    </>
  )
}

function NewProposal({ onClose, onSaved }) {
  const [kind, setKind] = useState('investment')
  const [policy, setPolicy] = useState('equal')
  const [error, setError] = useState(null)
  const inTwoWeeks = new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10)

  async function onSubmit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    const body = {
      kind,
      title: f.title,
      description: f.description,
      voting_deadline: f.voting_deadline,
      threshold_pct: Number(f.threshold_pct),
      document_url: f.document_url || null,
    }
    if (kind === 'investment') {
      Object.assign(body, {
        business_name: f.business_name,
        amount_requested: f.amount_requested,
        distribution_policy: policy,
        policy_notes: f.policy_notes || null,
      })
    }
    try {
      await api.post('/api/proposals', body)
      onSaved()
    } catch (err) {
      setError(err)
    }
  }

  return (
    <Modal title="New proposal" onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        <Field label="Type">
          <Select value={kind} onChange={(e) => setKind(e.target.value)} options={[['investment', 'Invest in a business'], ['general', 'General decision']]} />
        </Field>
        <Field label="Title">
          <input name="title" className="input" minLength={5} required />
        </Field>
        <Field label="Details" hint="What, why, risks, who runs it, expected return.">
          <textarea name="description" className="input" rows={4} minLength={10} required />
        </Field>
        {kind === 'investment' && (
          <>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Business name">
                <input name="business_name" className="input" required />
              </Field>
              <Field label="Amount to invest (৳)">
                <input name="amount_requested" type="number" min="1" step="0.01" className="input" required />
              </Field>
            </div>
            <Field label="How will profits be shared?" hint="This agreement is saved with the investment if approved.">
              <Select value={policy} onChange={(e) => setPolicy(e.target.value)} options={POLICIES} />
            </Field>
            <Field label={policy === 'custom' ? 'Custom agreement (required)' : 'Agreement notes (optional)'}>
              <textarea name="policy_notes" className="input" rows={2} required={policy === 'custom'} />
            </Field>
          </>
        )}
        <div className="grid grid-cols-2 gap-3">
          <Field label="Voting closes">
            <input name="voting_deadline" type="date" min={todayISO()} defaultValue={inTwoWeeks} className="input" required />
          </Field>
          <Field label="Yes votes needed">
            <Select name="threshold_pct" defaultValue="50" options={[['50', 'More than half'], ['66', 'Two thirds'], ['75', 'Three quarters']]} />
          </Field>
        </div>
        <Field label="Document link (optional)" hint="Business plan, quote or agreement on Google Drive.">
          <input name="document_url" type="url" className="input" placeholder="https://" />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Open for voting")}</button>
        </div>
      </form>
    </Modal>
  )
}
