import { useState } from 'react'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, ReasonModal, Select, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { ACCOUNTS, bdt, dateLabel, labelOf, todayISO } from '../utils/format'
import { t } from '../i18n/index'

const TYPES = [
  ['', 'All types'],
  ['contribution', 'Contributions'],
  ['expense', 'Expenses'],
  ['deposit', 'Deposits'],
  ['withdrawal', 'Withdrawals'],
  ['transfer', 'Transfers'],
  ['adjustment', 'Adjustments'],
  ['reversal', 'Reversals'],
]

export default function Ledger() {
  const { isFinance } = useAuth()
  const [type, setType] = useState('')
  const { data, error, loading, reload } = useApi(`/api/transactions${type ? `?type=${type}` : ''}`)
  const [modal, setModal] = useState(null) // 'entry' | 'transfer'
  const [reversing, setReversing] = useState(null)
  const [actionError, setActionError] = useState(null)

  return (
    <>
      <PageHeader
        title="Ledger"
        subtitle="Every movement of group money. Entries are permanent; mistakes are corrected with a visible reversal."
        actions={
          isFinance && (
            <>
              <button className="btn-secondary" onClick={() => setModal('transfer')}>
                {t("Move between accounts")}
              </button>
              <button className="btn-primary" onClick={() => setModal('entry')}>
                {t("New entry")}
              </button>
            </>
          )
        }
      />
      {data && (
        <div className="mb-4 flex flex-wrap gap-2 text-sm">
          <span className="rounded-lg bg-brand-600 px-3 py-1.5 font-semibold text-white">{t("Total")}{' '} {bdt(data.balances.total)}</span>
          {Object.entries(data.balances.by_account)
            .filter(([, v]) => Number(v) !== 0)
            .map(([k, v]) => (
              <span key={k} className="rounded-lg bg-white px-3 py-1.5 ring-1 ring-brand-100">
                {labelOf(ACCOUNTS, k)} {bdt(v)}
              </span>
            ))}
        </div>
      )}
      <div className="mb-3 max-w-xs">
        <Select value={type} onChange={(e) => setType(e.target.value)} options={TYPES} />
      </div>
      <ErrorBox error={error || actionError} />
      {loading && !data ? (
        <Loading />
      ) : (
        <Table head={['Date', 'Reference', 'Type', 'Account', 'Description', 'In', 'Out', '']} empty="No ledger entries.">
          {(data?.transactions || []).map((tx) => (
            <tr key={tx.id} className={tx.is_reversed ? 'text-ink-faint' : ''}>
              <td className="td">{dateLabel(tx.txn_date)}</td>
              <td className="td font-mono text-xs">{tx.reference}</td>
              <td className="td">
                <Badge kind={tx.txn_type === 'reversal' ? 'reversed' : undefined}>{tx.txn_type}</Badge>
              </td>
              <td className="td">{labelOf(ACCOUNTS, tx.account)}</td>
              <td className="td max-w-sm truncate" title={tx.description}>
                {tx.description}
              </td>
              <td className="td tabular-nums text-brand-600">{tx.direction === 'in' ? bdt(tx.amount) : ''}</td>
              <td className="td tabular-nums text-flag-700">{tx.direction === 'out' ? bdt(tx.amount) : ''}</td>
              <td className="td text-right">
                {tx.is_reversed ? (
                  <span className="text-xs">{t("reversed")}</span>
                ) : (
                  isFinance &&
                  !['reversal', 'contribution'].includes(tx.txn_type) && (
                    <button className="btn-secondary px-2 py-1" onClick={() => setReversing(tx)}>
                      {t("Reverse")}
                    </button>
                  )
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}

      {modal && (
        <EntryModal
          kind={modal}
          onClose={() => setModal(null)}
          onSaved={() => {
            setModal(null)
            reload()
          }}
        />
      )}
      {reversing && (
        <ReasonModal
          title={`Reverse ${reversing.reference}`}
          confirmLabel="Post reversal"
          onClose={() => setReversing(null)}
          onSubmit={async (reason) => {
            try {
              await api.post(`/api/transactions/${reversing.id}/reverse`, { reason })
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

function EntryModal({ kind, onClose, onSaved }) {
  const [error, setError] = useState(null)
  const [txnType, setTxnType] = useState('deposit')

  async function onSubmit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    try {
      if (kind === 'transfer') {
        if (!f.description) delete f.description
        await api.post('/api/transactions/transfer', f)
      } else {
        const body = { ...f, txn_type: txnType }
        if (txnType !== 'adjustment') delete body.direction
        await api.post('/api/transactions', body)
      }
      onSaved()
    } catch (err) {
      setError(err)
    }
  }

  return (
    <Modal title={kind === 'transfer' ? 'Move money between accounts' : 'New ledger entry'} onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        {kind === 'transfer' ? (
          <div className="grid grid-cols-2 gap-3">
            <Field label="From">
              <Select name="from_account" defaultValue="cash" options={ACCOUNTS} />
            </Field>
            <Field label="To">
              <Select name="to_account" defaultValue="bank" options={ACCOUNTS} />
            </Field>
          </div>
        ) : (
          <>
            <Field label="Type" hint="Member contributions go through Payments; expenses through Expenses.">
              <Select
                value={txnType}
                onChange={(e) => setTxnType(e.target.value)}
                options={[
                  ['deposit', 'Deposit (e.g. bank interest, other income)'],
                  ['withdrawal', 'Withdrawal'],
                  ['adjustment', 'Adjustment (opening balance, correction)'],
                ]}
              />
            </Field>
            {txnType === 'adjustment' && (
              <Field label="Direction">
                <Select name="direction" options={[['in', 'Adds money'], ['out', 'Removes money']]} />
              </Field>
            )}
            <Field label="Account">
              <Select name="account" options={ACCOUNTS} />
            </Field>
          </>
        )}
        <div className="grid grid-cols-2 gap-3">
          <Field label="Amount (৳)">
            <input name="amount" type="number" min="0.01" step="0.01" className="input" required />
          </Field>
          <Field label="Date">
            <input name="txn_date" type="date" max={todayISO()} defaultValue={todayISO()} className="input" required />
          </Field>
        </div>
        <Field label="Description">
          <input name="description" className="input" minLength={3} required={kind !== 'transfer'} />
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
