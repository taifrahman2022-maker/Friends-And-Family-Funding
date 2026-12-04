import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, PageHeader, Select } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { dateTimeLabel } from '../utils/format'
import { AddDocument } from './Documents'
import { t } from '../i18n/index'

export default function MeetingDetail() {
  const { id } = useParams()
  const { isFinance } = useAuth()
  const { data: m, error, loading, reload } = useApi(`/api/meetings/${id}`)
  const [actionError, setActionError] = useState(null)
  const [saved, setSaved] = useState('')
  const [addingDoc, setAddingDoc] = useState(false)

  if (loading && !m) return <Loading />
  if (error) return <ErrorBox error={error} />

  async function save(fn, msg) {
    setActionError(null)
    try {
      await fn()
      setSaved(msg)
      reload()
    } catch (err) {
      setActionError(err)
    }
  }

  return (
    <>
      <Link to="/meetings" className="text-sm text-brand-600 hover:underline">
        {t("← All meetings")}
      </Link>
      <PageHeader
        title={m.title}
        subtitle={`${dateTimeLabel(m.scheduled_at)}${m.location ? ` · ${m.location}` : ''}`}
        actions={
          isFinance &&
          m.status === 'scheduled' && (
            <button
              className="btn-secondary"
              onClick={() => window.confirm('Cancel this meeting? Members will be notified.') && save(() => api.patch(`/api/meetings/${m.id}`, { status: 'cancelled' }), 'Meeting cancelled')}
            >
              {t("Cancel meeting")}
            </button>
          )
        }
      />
      <div className="mb-3 flex items-center gap-2">
        <Badge kind={m.status === 'held' ? 'paid' : m.status === 'cancelled' ? 'reversed' : 'pending'}>{m.status}</Badge>
        {saved && <span className="text-sm text-brand-600">{saved}</span>}
      </div>
      <ErrorBox error={actionError} />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <div className="card">
            <h2 className="mb-2 font-semibold">{t("Agenda")}</h2>
            <p className="whitespace-pre-wrap text-sm text-ink">{m.agenda || '—'}</p>
          </div>

          {isFinance ? (
            <form
              className="card"
              onSubmit={(e) => {
                e.preventDefault()
                const f = Object.fromEntries(new FormData(e.currentTarget))
                save(() => api.patch(`/api/meetings/${m.id}`, { minutes: f.minutes || null, decisions: f.decisions || null, status: f.status }), 'Minutes saved')
              }}
            >
              <h2 className="mb-2 font-semibold">{t("Minutes and decisions")}</h2>
              <Field label="Minutes">
                <textarea name="minutes" className="input" rows={6} defaultValue={m.minutes || ''} />
              </Field>
              <Field label="Decisions" hint="One per line. For money decisions, also create a proposal so it's voted and recorded.">
                <textarea name="decisions" className="input" rows={3} defaultValue={m.decisions || ''} />
              </Field>
              <Field label="Status">
                <Select name="status" defaultValue={m.status === 'scheduled' ? 'held' : m.status} options={[['scheduled', 'Scheduled'], ['held', 'Held'], ['cancelled', 'Cancelled']]} />
              </Field>
              <button className="btn-primary">{t("Save minutes")}</button>
            </form>
          ) : (
            <div className="card">
              <h2 className="mb-2 font-semibold">{t("Minutes")}</h2>
              <p className="whitespace-pre-wrap text-sm text-ink">{m.minutes || t("Not posted yet.")}</p>
              {m.decisions && (
                <>
                  <h3 className="mb-1 mt-3 text-sm font-semibold">{t("Decisions")}</h3>
                  <p className="whitespace-pre-wrap text-sm text-ink">{m.decisions}</p>
                </>
              )}
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div className="card">
            <h2 className="mb-2 font-semibold">{t("Attendance")}</h2>
            <ul className="divide-y divide-brand-50 text-sm">
              {m.attendance.map((a) => (
                <li key={a.member_id} className="flex items-center justify-between gap-2 py-1.5">
                  <span>{a.member}</span>
                  {isFinance ? (
                    <select
                      className="rounded border border-brand-100 px-1 py-0.5 text-xs"
                      value={a.status || ''}
                      onChange={(e) =>
                        save(() => api.put(`/api/meetings/${m.id}/attendance`, { attendance: [{ member_id: a.member_id, status: e.target.value || null }] }), 'Attendance saved')
                      }
                    >
                      <option value="">—</option>
                      <option value="present">{t("Present")}</option>
                      <option value="absent">{t("Absent")}</option>
                      <option value="excused">{t("Excused")}</option>
                    </select>
                  ) : (
                    <span className="text-xs text-ink-soft">{a.status || '—'}</span>
                  )}
                </li>
              ))}
            </ul>
          </div>
          <div className="card">
            <h2 className="mb-2 font-semibold">{t("Documents")}</h2>
            {m.documents.length === 0 && <p className="text-sm text-ink-soft">{t("None yet.")}</p>}
            <ul className="space-y-1 text-sm">
              {m.documents.map((d) => (
                <li key={d.id}>
                  {d.source === 'link' ? (
                    <a className="text-brand-600 underline" href={d.url} target="_blank" rel="noreferrer">
                      {d.title}
                    </a>
                  ) : (
                    <Link className="text-brand-600 underline" to="/documents">
                      {d.title}
                    </Link>
                  )}
                </li>
              ))}
            </ul>
            <button className="btn-secondary mt-3 w-full" onClick={() => setAddingDoc(true)}>
              {t("Add document")}
            </button>
          </div>
        </div>
      </div>
      {addingDoc && (
        <AddDocument
          preset={{ meeting_id: m.id, category: 'meeting_minutes' }}
          onClose={() => setAddingDoc(false)}
          onSaved={() => {
            setAddingDoc(false)
            reload()
          }}
        />
      )}
    </>
  )
}
