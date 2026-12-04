import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, ReasonModal, Select, StatCard, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { ACCOUNTS, bdt, dateLabel, labelOf, POLICIES, todayISO } from '../utils/format'
import { t } from '../i18n/index'

const ENTRY_KINDS = [
  ['capital_invested', 'Capital invested (group pays the business)'],
  ['capital_returned', 'Capital returned (business pays back)'],
  ['profit_received', 'Profit received by the group'],
  ['business_income', 'Business income (report only, no cash)'],
  ['business_expense', 'Business expense (report only, no cash)'],
  ['loss', 'Loss (report only, no cash)'],
]

export default function InvestmentDetail() {
  const { id } = useParams()
  const { isFinance } = useAuth()
  const { data: inv, error, loading, reload } = useApi(`/api/investments/${id}`)
  const [modal, setModal] = useState(null) // 'entry' | 'distribute' | 'policy' | 'edit'
  const [reversing, setReversing] = useState(null)
  const [actionError, setActionError] = useState(null)

  if (loading && !inv) return <Loading />
  if (error) return <ErrorBox error={error} />
  const p = inv.position
  const done = () => {
    setModal(null)
    reload()
  }

  return (
    <>
      <Link to="/investments" className="text-sm text-brand-600 hover:underline">
        {t("← All investments")}
      </Link>
      <PageHeader
        title={inv.name}
        subtitle={[`Started ${dateLabel(inv.start_date)}`, inv.group_ownership_pct && `Group owns ${Number(inv.group_ownership_pct)}%`, inv.partners && `Partners: ${inv.partners}`]
          .filter(Boolean)
          .join(' · ')}
        actions={
          isFinance && (
            <>
              <button className="btn-secondary" onClick={() => setModal('edit')}>
                {t("Edit details")}
              </button>
              <button className="btn-secondary" onClick={() => setModal('distribute')} disabled={Number(p.undistributed_profit) <= 0}>
                {t("Distribute profit")}
              </button>
              <button className="btn-primary" onClick={() => setModal('entry')}>
                {t("Record entry")}
              </button>
            </>
          )
        }
      />
      <ErrorBox error={actionError} />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Invested" value={bdt(p.invested)} hint={inv.approved_amount ? `of ${bdt(inv.approved_amount)} approved` : null} />
        <StatCard label="Capital outstanding" value={bdt(p.capital_outstanding)} tone="warn" hint={`${bdt(p.capital_returned)} returned`} />
        <StatCard label="Profit received" value={bdt(p.profit_received)} tone="good" hint={`${bdt(p.undistributed_profit)} not yet distributed`} />
        <StatCard
          label="Business profit (reported)"
          value={bdt(p.business_profit)}
          tone={Number(p.business_profit) >= 0 ? 'good' : 'bad'}
          hint={`Income ${bdt(p.business_income)} − expenses ${bdt(p.business_expense)}`}
        />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="card lg:col-span-2">
          <h2 className="mb-2 font-semibold">{t("About")}</h2>
          <p className="whitespace-pre-wrap text-sm text-ink">{inv.description || '—'}</p>
          <div className="mt-3 flex flex-wrap gap-3 text-sm">
            {inv.agreement_url && (
              <a className="text-brand-600 underline" href={inv.agreement_url} target="_blank" rel="noreferrer">
                {t("Signed agreement")}
              </a>
            )}
            {inv.proposal_id && (
              <Link className="text-brand-600 underline" to={`/proposals/${inv.proposal_id}`}>
                {t("Approving vote")}
              </Link>
            )}
          </div>
        </div>
        <div className="card">
          <h2 className="mb-2 font-semibold">{t("Profit-sharing agreement")}</h2>
          {inv.policy ? (
            <>
              <p className="text-sm font-medium">{labelOf(POLICIES, inv.policy.policy)}</p>
              {inv.policy.notes && <p className="mt-1 whitespace-pre-wrap text-sm text-ink-soft">{inv.policy.notes}</p>}
              <p className="mt-1 text-xs text-ink-soft">
                {t("Since")}{' '} {dateLabel(inv.policy.effective_from)}
                {inv.policy.proposal_id && (
                  <>
                    {' '}{t("· approved by")}{' '} <Link className="underline" to={`/proposals/${inv.policy.proposal_id}`}>{t("vote #")}{inv.policy.proposal_id}</Link>
                  </>
                )}
              </p>
              {inv.policies.length > 1 && <p className="mt-2 text-xs text-ink-soft">{inv.policies.length - 1} {t("earlier agreement(s) kept on record.")}</p>}
            </>
          ) : (
            <p className="text-sm text-ink-soft">{t("None")}</p>
          )}
          {isFinance && (
            <button className="btn-secondary mt-3 w-full" onClick={() => setModal('policy')}>
              {t("Change agreement (needs an approved vote)")}
            </button>
          )}
        </div>
      </div>

      <h2 className="mb-2 mt-6 font-semibold">{t("History")}</h2>
      <Table head={['Date', 'Entry', 'Amount', 'Ledger ref', 'Details', '']} empty="Nothing recorded yet.">
        {inv.entries.map((e) => (
          <tr key={e.id} className={e.voided ? 'text-ink-faint line-through' : ''}>
            <td className="td">{dateLabel(e.txn_date)}</td>
            <td className="td">
              {e.label} {!e.moves_cash && <span className="text-xs text-ink-faint">{t("(report)")}</span>}
            </td>
            <td className="td tabular-nums">{bdt(e.amount)}</td>
            <td className="td font-mono text-xs">{e.reference || (e.shares.length ? `${e.shares.length} payouts` : '—')}</td>
            <td className="td max-w-sm whitespace-normal text-xs text-ink-soft">
              {e.description}
              {e.shares.length > 0 && <div>{e.shares.map((s) => `${s.member} ${bdt(s.amount)}`).join(' · ')}</div>}
              {e.document_url && (
                <a className="ml-1 text-brand-600 underline" href={e.document_url} target="_blank" rel="noreferrer">
                  {t("document")}
                </a>
              )}
            </td>
            <td className="td text-right">
              {e.voided ? (
                <Badge kind="reversed">{t("reversed")}</Badge>
              ) : (
                isFinance && (
                  <button className="btn-secondary px-2 py-1" onClick={() => setReversing(e)}>
                    {t("Reverse")}
                  </button>
                )
              )}
            </td>
          </tr>
        ))}
      </Table>

      {modal === 'entry' && <EntryModal inv={inv} onClose={() => setModal(null)} onSaved={done} />}
      {modal === 'distribute' && <DistributeModal inv={inv} onClose={() => setModal(null)} onSaved={done} />}
      {modal === 'policy' && <PolicyModal inv={inv} onClose={() => setModal(null)} onSaved={done} />}
      {modal === 'edit' && <EditModal inv={inv} onClose={() => setModal(null)} onSaved={done} />}
      {reversing && (
        <ReasonModal
          title={`Reverse: ${reversing.label} ${bdt(reversing.amount)}`}
          confirmLabel="Post reversal"
          onClose={() => setReversing(null)}
          onSubmit={async (reason) => {
            try {
              await api.post(`/api/investments/${inv.id}/entries/${reversing.id}/reverse`, { reason })
              reload()
            } catch (err) {
              setActionError(err)
            }
            setReversing(null)
          }}
        />
      )}
    </>
  )
}

function useSubmit(onSaved) {
  const [error, setError] = useState(null)
  const run = async (fn) => {
    try {
      await fn()
      onSaved()
    } catch (err) {
      setError(err)
    }
  }
  return [error, run]
}

function EntryModal({ inv, onClose, onSaved }) {
  const [kind, setKind] = useState('capital_invested')
  const [error, run] = useSubmit(onSaved)
  const cash = ['capital_invested', 'capital_returned', 'profit_received'].includes(kind)
  return (
    <Modal title={`Record entry — ${inv.name}`} onClose={onClose}>
      <ErrorBox error={error} />
      <form
        onSubmit={(e) => {
          e.preventDefault()
          const f = Object.fromEntries(new FormData(e.currentTarget))
          run(() => api.post(`/api/investments/${inv.id}/entries`, { ...f, kind, description: f.description || null, document_url: f.document_url || null }))
        }}
      >
        <Field label="What happened">
          <Select value={kind} onChange={(e) => setKind(e.target.value)} options={ENTRY_KINDS} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Amount (৳)">
            <input name="amount" type="number" min="0.01" step="0.01" className="input" required />
          </Field>
          <Field label="Date">
            <input name="txn_date" type="date" max={todayISO()} defaultValue={todayISO()} className="input" required />
          </Field>
        </div>
        {cash && (
          <Field label={kind === 'capital_invested' ? 'Paid from' : 'Received into'} hint="This also goes into the group ledger.">
            <Select name="account" defaultValue="bank" options={ACCOUNTS} />
          </Field>
        )}
        <Field label="Description (optional)">
          <input name="description" className="input" />
        </Field>
        <Field label="Document link (optional)" hint="Receipt, bank slip or the business's statement.">
          <input name="document_url" type="url" className="input" placeholder="https://" />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Save")}</button>
        </div>
      </form>
    </Modal>
  )
}

function DistributeModal({ inv, onClose, onSaved }) {
  const available = inv.position.undistributed_profit
  const custom = inv.policy?.policy === 'custom'
  const [amount, setAmount] = useState(available)
  const [preview, setPreview] = useState(null)
  const [previewError, setPreviewError] = useState(null)
  const [error, run] = useSubmit(onSaved)
  const members = useApi(custom ? '/api/members' : null)
  const [shares, setShares] = useState({})

  useEffect(() => {
    if (custom || !(Number(amount) > 0)) return
    const timer = setTimeout(() => {
      api
        .get(`/api/investments/${inv.id}/distribution-preview?amount=${encodeURIComponent(amount)}`)
        .then((d) => {
          setPreview(d)
          setPreviewError(null)
        })
        .catch(setPreviewError)
    }, 300)
    return () => clearTimeout(timer)
  }, [amount, custom, inv.id])

  const customTotal = Object.values(shares).reduce((s, v) => s + (Number(v) || 0), 0)

  return (
    <Modal title={`Distribute profit — ${inv.name}`} onClose={onClose}>
      <ErrorBox error={error || previewError} />
      <p className="mb-3 text-sm text-ink-soft">
        {t("Agreement:")}{' '} <b>{labelOf(POLICIES, inv.policy?.policy)}</b>{t(". Available to distribute:")}{' '} <b>{bdt(available)}</b>{t(". Each member's share is paid out of the group account and recorded in the ledger under their name.")}
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          const f = Object.fromEntries(new FormData(e.currentTarget))
          const body = { amount, txn_date: f.txn_date, account: f.account, description: f.description || null }
          if (custom) body.shares = Object.entries(shares).filter(([, v]) => Number(v) > 0).map(([member_id, a]) => ({ member_id: Number(member_id), amount: String(a) }))
          run(() => api.post(`/api/investments/${inv.id}/distribute`, body))
        }}
      >
        <div className="grid grid-cols-2 gap-3">
          <Field label="Total to distribute (৳)">
            <input type="number" min="0.01" max={available} step="0.01" className="input" value={amount} onChange={(e) => setAmount(e.target.value)} required />
          </Field>
          <Field label="Date paid">
            <input name="txn_date" type="date" max={todayISO()} defaultValue={todayISO()} className="input" required />
          </Field>
        </div>
        <Field label="Paid from">
          <Select name="account" defaultValue="bank" options={ACCOUNTS} />
        </Field>
        <Field label="Note (optional)">
          <input name="description" className="input" />
        </Field>

        <h3 className="mb-2 mt-2 text-sm font-semibold">{t("Shares")}</h3>
        {custom ? (
          <div className="mb-3 space-y-2">
            {(members.data || [])
              .filter((m) => m.status === 'active')
              .map((m) => (
                <label key={m.id} className="flex items-center justify-between gap-3 text-sm">
                  <span>{m.full_name}</span>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    className="input w-32"
                    value={shares[m.id] ?? ''}
                    onChange={(e) => setShares({ ...shares, [m.id]: e.target.value })}
                  />
                </label>
              ))}
            <p className={`text-sm ${Math.abs(customTotal - Number(amount)) < 0.005 ? 'text-brand-600' : 'text-flag-700'}`}>
              {t("Shares total")}{' '} {bdt(customTotal)} {t("of")}{' '} {bdt(amount)}
            </p>
          </div>
        ) : (
          <ul className="mb-3 divide-y divide-brand-50 rounded-lg border border-brand-100 text-sm">
            {(preview?.shares || []).map((s) => (
              <li key={s.member_id} className="flex justify-between px-3 py-1.5">
                <span>{s.member}</span>
                <span className="tabular-nums">{bdt(s.amount)}</span>
              </li>
            ))}
          </ul>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Pay out")}{' '} {bdt(amount)}</button>
        </div>
      </form>
    </Modal>
  )
}

function PolicyModal({ inv, onClose, onSaved }) {
  const approved = useApi('/api/proposals?status=approved')
  const [error, run] = useSubmit(onSaved)
  return (
    <Modal title="Change profit-sharing agreement" onClose={onClose}>
      <ErrorBox error={error} />
      <p className="mb-3 text-sm text-ink-soft">
        {t("A new agreement needs its own approved vote. Create a General proposal first. The current agreement stays on record.")}
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          const f = Object.fromEntries(new FormData(e.currentTarget))
          run(() => api.post(`/api/investments/${inv.id}/policy`, { ...f, proposal_id: Number(f.proposal_id), notes: f.notes || null }))
        }}
      >
        <Field label="Approved by">
          <Select
            name="proposal_id"
            required
            options={[['', 'Choose the approved proposal…'], ...(approved.data || []).map((p) => [p.id, `#${p.id} ${p.title}`])]}
          />
        </Field>
        <Field label="New agreement">
          <Select name="policy" options={POLICIES} />
        </Field>
        <Field label="Notes">
          <textarea name="notes" className="input" rows={2} />
        </Field>
        <Field label="Applies from">
          <input name="effective_from" type="date" defaultValue={todayISO()} className="input" required />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Save agreement")}</button>
        </div>
      </form>
    </Modal>
  )
}

function EditModal({ inv, onClose, onSaved }) {
  const [error, run] = useSubmit(onSaved)
  return (
    <Modal title="Edit investment details" onClose={onClose}>
      <ErrorBox error={error} />
      <form
        onSubmit={(e) => {
          e.preventDefault()
          const f = Object.fromEntries(new FormData(e.currentTarget))
          run(() =>
            api.patch(`/api/investments/${inv.id}`, {
              description: f.description || null,
              partners: f.partners || null,
              group_ownership_pct: f.group_ownership_pct || null,
              agreement_url: f.agreement_url || null,
              status: f.status,
            }),
          )
        }}
      >
        <Field label="Description">
          <textarea name="description" className="input" rows={3} defaultValue={inv.description || ''} />
        </Field>
        <Field label="Partners">
          <input name="partners" className="input" defaultValue={inv.partners || ''} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Group ownership %">
            <input name="group_ownership_pct" type="number" min="0.01" max="100" step="0.01" className="input" defaultValue={inv.group_ownership_pct || ''} />
          </Field>
          <Field label="Status">
            <Select name="status" defaultValue={inv.status} options={[['active', 'Active'], ['closed', 'Closed']]} />
          </Field>
        </div>
        <Field label="Signed agreement link">
          <input name="agreement_url" type="url" className="input" defaultValue={inv.agreement_url || ''} />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Save")}</button>
        </div>
      </form>
    </Modal>
  )
}
