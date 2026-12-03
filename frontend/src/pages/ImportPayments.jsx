import { useState } from 'react'
import { Badge, ErrorBox, Modal, Table } from '../components/ui'
import { api, download } from '../services/api'
import { bdt, dateLabel, labelOf, METHODS } from '../utils/format'

// Bring in past payments from a CSV: preview first, then save. Rows already in the system are skipped.
export default function ImportPayments({ onClose, onSaved }) {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function send(dryRun) {
    const fd = new FormData()
    fd.set('file', file)
    fd.set('dry_run', dryRun ? 'true' : 'false')
    setBusy(true)
    setError(null)
    try {
      const r = await api.upload('/api/payments/import', fd)
      setResult(r)
      if (r.saved) onSaved?.()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const s = result?.summary
  return (
    <Modal title="Import past payments" onClose={onClose}>
      <ol className="mb-3 list-decimal space-y-1 pl-5 text-sm text-slate-600">
        <li>
          <button className="text-brand-600 underline" onClick={() => download('/api/payments/import/template', 'faff-payments-template.csv').catch(setError)}>
            Download the template
          </button>{' '}
          and fill one row per payment (Excel → Save as CSV).
        </li>
        <li>Member can be the full name exactly as on the Members page, or their email.</li>
        <li>Preview checks every row. Nothing is saved until you press Import, and nothing at all if any row has an error.</li>
      </ol>
      <ErrorBox error={error} />
      <input
        type="file"
        accept=".csv,text/csv"
        className="input mb-3"
        onChange={(e) => {
          setFile(e.target.files[0] || null)
          setResult(null)
        }}
      />
      {s && (
        <div className={`mb-3 rounded-lg p-3 text-sm ${s.errors ? 'bg-red-50 text-red-800' : result.saved ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-50'}`}>
          {result.saved ? 'Imported: ' : 'Preview: '}
          {s.new} new payment{s.new === 1 ? '' : 's'} ({bdt(s.new_total)}), {s.exists} already recorded, {s.errors} with errors.
          {s.errors > 0 && ' Fix the rows marked in red and choose the file again.'}
        </div>
      )}
      {result && (
        <div className="mb-3 max-h-72 overflow-y-auto">
          <Table head={['Row', 'Member', 'Amount', 'Date', 'Method', 'Status']}>
            {result.rows.map((r) => (
              <tr key={r.row}>
                <td className="td">{r.row}</td>
                <td className="td">{r.member}</td>
                <td className="td tabular-nums">{r.amount ? bdt(r.amount) : '—'}</td>
                <td className="td">{r.paid_on ? dateLabel(r.paid_on) : '—'}</td>
                <td className="td">{r.method ? labelOf(METHODS, r.method) : '—'}</td>
                <td className="td whitespace-normal">
                  {r.status === 'error' ? (
                    <span className="text-xs text-red-700">{r.errors.join('; ')}</span>
                  ) : (
                    <Badge kind={r.status === 'new' ? 'paid' : 'reversed'}>{r.status === 'new' ? 'new' : 'already recorded'}</Badge>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        </div>
      )}
      <div className="flex justify-end gap-2">
        <button className="btn-secondary" onClick={onClose}>
          {result?.saved ? 'Close' : 'Cancel'}
        </button>
        {!result?.saved && (
          <>
            <button className="btn-secondary" disabled={!file || busy} onClick={() => send(true)}>
              Preview
            </button>
            <button className="btn-primary" disabled={!file || busy || !s || s.errors > 0 || s.new === 0} onClick={() => send(false)}>
              Import {s?.new || ''} as verified
            </button>
          </>
        )}
      </div>
    </Modal>
  )
}
