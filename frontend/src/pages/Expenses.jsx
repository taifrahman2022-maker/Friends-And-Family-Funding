import { useState } from 'react'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, ReasonModal, Select, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { ACCOUNTS, bdt, dateLabel, EXPENSE_CATEGORIES, labelOf, todayISO } from '../utils/format'
import { t } from '../i18n/index'

export default function Expenses() {
  const { isFinance } = useAuth()
  const { data, error, loading, reload } = useApi('/api/expenses')
  const [adding, setAdding] = useState(false)
  const [voiding, setVoiding] = useState(null)
  const [actionError, setActionError] = useState(null)

  const total = (data || []).filter((e) => !e.voided).reduce((s, e) => s + Number(e.amount), 0)

  return (
    <>
      <PageHeader
        title="Expenses"
        subtitle={`Group spending, recorded in the ledger. Total (excluding voided): ${bdt(total)}`}
        actions={isFinance && <button className="btn-primary" onClick={() => setAdding(true)}>{t("Record expense")}</button>}
      />
      <ErrorBox error={error || actionError} />
      {loading && !data ? (
        <Loading />
      ) : (
        <Table head={['Date', 'Category', 'Description', 'Paid from', 'Amount', 'Ledger ref', '']} empty="No expenses recorded.">
          {(data || []).map((e) => (
            <tr key={e.id} className={e.voided ? 'text-ink-faint line-through' : ''}>
              <td className="td">{dateLabel(e.expense_date)}</td>
              <td className="td">{labelOf(EXPENSE_CATEGORIES, e.category)}</td>
              <td className="td max-w-xs truncate">
                {e.description}
                {e.receipt_url && (
                  <a href={e.receipt_url} target="_blank" rel="noreferrer" className="ml-2 text-brand-600 underline">
                    {t("receipt")}
                  </a>
                )}
              </td>
              <td className="td">{labelOf(ACCOUNTS, e.paid_from)}</td>
              <td className="td tabular-nums">{bdt(e.amount)}</td>
              <td className="td font-mono text-xs">{e.reference}</td>
              <td className="td text-right">
                {e.voided ? (
                  <Badge kind="reversed">{t("voided")}</Badge>
                ) : (
                  isFinance && (
                    <button className="btn-secondary px-2 py-1" onClick={() => setVoiding(e)}>
                      {t("Void")}
                    </button>
                  )
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
      {adding && (
        <AddExpense
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false)
            reload()
          }}
        />
      )}
      {voiding && (
        <ReasonModal
          title={`Void expense of ${bdt(voiding.amount)}`}
          confirmLabel="Void expense"
          onClose={() => setVoiding(null)}
          onSubmit={async (reason) => {
            try {
              await api.post(`/api/transactions/${voiding.transaction_id}/reverse`, { reason })
              reload()
            } catch (err) {
              setActionError(err)
            }
            setVoiding(null)
          }}
        />
      )}
    </>
  )
}

function AddExpense({ onClose, onSaved }) {
  const [error, setError] = useState(null)
  async function onSubmit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    try {
      await api.post('/api/expenses', { ...f, receipt_url: f.receipt_url || null })
      onSaved()
    } catch (err) {
      setError(err)
    }
  }
  return (
    <Modal title="Record expense" onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Date">
            <input name="expense_date" type="date" max={todayISO()} defaultValue={todayISO()} className="input" required />
          </Field>
          <Field label="Amount (৳)">
            <input name="amount" type="number" min="0.01" step="0.01" className="input" required />
          </Field>
        </div>
        <Field label="Category">
          <Select name="category" options={EXPENSE_CATEGORIES} />
        </Field>
        <Field label="Paid from">
          <Select name="paid_from" options={ACCOUNTS} />
        </Field>
        <Field label="Description">
          <input name="description" className="input" minLength={3} required />
        </Field>
        <Field label="Receipt link (optional)">
          <input name="receipt_url" type="url" className="input" placeholder="https://" />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Save expense")}</button>
        </div>
      </form>
    </Modal>
  )
}
