import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { dateTimeLabel } from '../utils/format'
import { t } from '../i18n/index'

export default function Meetings() {
  const { isFinance } = useAuth()
  const { data, error, loading, reload } = useApi('/api/meetings')
  const [creating, setCreating] = useState(false)
  const now = Date.now()
  const upcoming = (data || []).filter((m) => m.status === 'scheduled' && new Date(m.scheduled_at).getTime() >= now - 3 * 3600e3)

  return (
    <>
      <PageHeader
        title="Meetings"
        subtitle="Schedule, attendance, minutes and decisions."
        actions={isFinance && <button className="btn-primary" onClick={() => setCreating(true)}>{t("Schedule meeting")}</button>}
      />
      <ErrorBox error={error} />
      {upcoming.length > 0 && (
        <div className="mb-4 grid gap-3 sm:grid-cols-2">
          {upcoming.map((m) => (
            <Link key={m.id} to={`/meetings/${m.id}`} className="card hover:border-brand-500">
              <div className="text-xs font-medium uppercase text-brand-600">{t("Upcoming")}</div>
              <div className="mt-1 font-semibold">{m.title}</div>
              <div className="text-sm text-ink-soft">{dateTimeLabel(m.scheduled_at)}</div>
              {m.location && <div className="truncate text-sm text-ink-soft">{m.location}</div>}
            </Link>
          ))}
        </div>
      )}
      {loading && !data ? (
        <Loading />
      ) : (
        <Table head={['Meeting', 'When', 'Where', 'Present', 'Minutes', 'Status']} empty="No meetings yet.">
          {(data || []).map((m) => (
            <tr key={m.id}>
              <td className="td">
                <Link to={`/meetings/${m.id}`} className="font-medium text-brand-600 hover:underline">
                  {m.title}
                </Link>
              </td>
              <td className="td">{dateTimeLabel(m.scheduled_at)}</td>
              <td className="td max-w-xs truncate">{m.location || '—'}</td>
              <td className="td">{m.status === 'held' ? m.present : '—'}</td>
              <td className="td">{m.has_minutes ? t("Yes") : '—'}</td>
              <td className="td">
                <Badge kind={m.status === 'held' ? 'paid' : m.status === 'cancelled' ? 'reversed' : 'pending'}>{m.status}</Badge>
              </td>
            </tr>
          ))}
        </Table>
      )}
      {creating && (
        <NewMeeting
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false)
            reload()
          }}
        />
      )}
    </>
  )
}

function NewMeeting({ onClose, onSaved }) {
  const [error, setError] = useState(null)
  async function onSubmit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    try {
      await api.post('/api/meetings', {
        title: f.title,
        scheduled_at: new Date(f.scheduled_at).toISOString(), // the browser's local time, sent with timezone
        location: f.location || null,
        agenda: f.agenda || null,
      })
      onSaved()
    } catch (err) {
      setError(err)
    }
  }
  return (
    <Modal title="Schedule meeting" onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        <Field label="Title">
          <input name="title" className="input" defaultValue="Monthly group meeting" minLength={3} required />
        </Field>
        <Field label="Date and time" hint="In your local time. Everyone is notified.">
          <input name="scheduled_at" type="datetime-local" className="input" required />
        </Field>
        <Field label="Place or online link">
          <input name="location" className="input" placeholder="e.g. Google Meet link or address" />
        </Field>
        <Field label="Agenda">
          <textarea name="agenda" className="input" rows={4} placeholder={'1. Contributions status\n2. Investment proposals\n3. Any other business'} />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Schedule")}</button>
        </div>
      </form>
    </Modal>
  )
}
