import { Link } from 'react-router-dom'
import { ErrorBox, Loading, PageHeader } from '../components/ui'
import { api } from '../services/api'
import { useApi } from '../services/useApi'
import { dateTimeLabel } from '../utils/format'

export default function Notifications() {
  const { data, error, loading, reload } = useApi('/api/notifications')

  async function markAll() {
    await api.post('/api/notifications/read', { all: true })
    window.dispatchEvent(new Event('faff:notifications'))
    reload()
  }
  async function open(n) {
    if (!n.read) {
      await api.post('/api/notifications/read', { ids: [n.id] })
      window.dispatchEvent(new Event('faff:notifications'))
    }
  }

  if (loading && !data) return <Loading />
  return (
    <>
      <PageHeader
        title="Notifications"
        subtitle="Payment confirmations, reminders, votes, meetings and investment updates."
        actions={data?.unread > 0 && <button className="btn-secondary" onClick={markAll}>Mark all as read</button>}
      />
      <ErrorBox error={error} />
      <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
        {(data?.items || []).length === 0 && <p className="p-6 text-center text-sm text-slate-400">Nothing yet.</p>}
        {(data?.items || []).map((n) => (
          <Link
            key={n.id}
            to={n.link || '#'}
            onClick={() => open(n)}
            className={`block px-4 py-3 hover:bg-slate-50 ${n.read ? '' : 'bg-brand-50'}`}
          >
            <div className="flex items-start justify-between gap-3">
              <span className={`text-sm ${n.read ? 'text-slate-700' : 'font-semibold text-slate-900'}`}>{n.title}</span>
              <span className="whitespace-nowrap text-xs text-slate-400">{dateTimeLabel(n.created_at)}</span>
            </div>
            {n.body && <p className="mt-0.5 text-sm text-slate-500">{n.body}</p>}
          </Link>
        ))}
      </div>
    </>
  )
}
