import { useState } from 'react'
import { ErrorBox, Field, PageHeader, Select, Table } from '../components/ui'
import PasswordModal from '../components/PasswordModal'
import { api, download } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, ROLE_LABELS } from '../utils/format'
import { t } from '../i18n/index'

export default function Admin() {
  const { isAdmin } = useAuth()
  return (
    <>
      <PageHeader title="Admin" subtitle="Contribution rules, dues, user accounts and the audit trail." />
      <div className="space-y-8">
        <Dues />
        <Reminders />
        <Rules canEdit={isAdmin} />
        {isAdmin && <Backup />}
        {isAdmin && <Users />}
        {isAdmin && <AuditTrail />}
      </div>
    </>
  )
}

function Dues() {
  const [msg, setMsg] = useState(null)
  const [error, setError] = useState(null)
  async function onSubmit(e) {
    e.preventDefault()
    const through = new FormData(e.currentTarget).get('through')
    try {
      const r = await api.post('/api/admin/dues/generate', { through })
      setMsg(`${r.created} new monthly dues created through ${through}.`)
      setError(null)
    } catch (err) {
      setError(err)
    }
  }
  return (
    <section>
      <h2 className="mb-2 font-semibold">{t("Monthly dues")}</h2>
      <p className="mb-3 text-sm text-ink-soft">
        {t("Dues up to the current month are created automatically. Generate ahead if you want members to see the rest of the year; advance payments are applied to new months automatically.")}
      </p>
      <ErrorBox error={error} />
      {msg && <p className="mb-3 text-sm text-brand-600">{msg}</p>}
      <form onSubmit={onSubmit} className="flex items-end gap-2">
        <Field label="Generate through">
          <input name="through" type="month" className="input" defaultValue={`${new Date().getFullYear()}-12`} required />
        </Field>
        <button className="btn-primary mb-3">{t("Generate")}</button>
      </form>
    </section>
  )
}

function Rules({ canEdit }) {
  const { data, error, reload } = useApi('/api/admin/rules')
  const [formError, setFormError] = useState(null)
  async function onSubmit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    try {
      await api.post('/api/admin/rules', {
        effective_from: `${f.effective_from}-01`,
        normal_amount: f.normal_amount,
        booster_amount: f.booster_amount,
        booster_months: f.booster_months.split(',').map((x) => Number(x.trim())).filter(Boolean),
        notes: f.notes || null,
      })
      e.target.reset()
      setFormError(null)
      reload()
    } catch (err) {
      setFormError(err)
    }
  }
  return (
    <section>
      <h2 className="mb-2 font-semibold">{t("Contribution rules")}</h2>
      <ErrorBox error={error} />
      <Table head={['From', 'Normal month', 'Booster', 'Booster months', 'Notes']}>
        {(data || []).map((r) => (
          <tr key={r.id}>
            <td className="td">{dateLabel(r.effective_from)}</td>
            <td className="td tabular-nums">{bdt(r.normal_amount)}</td>
            <td className="td tabular-nums">{bdt(r.booster_amount)}</td>
            <td className="td">{r.booster_months}</td>
            <td className="td whitespace-normal text-xs text-ink-soft">{r.notes}</td>
          </tr>
        ))}
      </Table>
      {canEdit && (
        <details className="mt-3">
          <summary className="cursor-pointer text-sm text-brand-600">{t("Add a new rule (applies from a future month)")}</summary>
          <ErrorBox error={formError} />
          <form onSubmit={onSubmit} className="mt-3 grid gap-x-3 sm:grid-cols-4">
            <Field label="Starts">
              <input name="effective_from" type="month" className="input" required />
            </Field>
            <Field label="Normal (৳)">
              <input name="normal_amount" type="number" min="1" step="0.01" className="input" required />
            </Field>
            <Field label="Booster (৳)">
              <input name="booster_amount" type="number" min="1" step="0.01" className="input" required />
            </Field>
            <Field label="Booster months">
              <input name="booster_months" className="input" defaultValue="6, 11" />
            </Field>
            <div className="sm:col-span-3">
              <Field label="Notes (e.g. date of the group decision)">
                <input name="notes" className="input" />
              </Field>
            </div>
            <button className="btn-primary self-center">{t("Save rule")}</button>
          </form>
        </details>
      )}
    </section>
  )
}

// Roles each person may hand out: only the Super Admin appoints Admins.
export function assignableRoles(myRole) {
  const all = Object.entries(ROLE_LABELS)
  return myRole === 'super_admin' ? all : all.filter(([r]) => !['super_admin', 'admin'].includes(r))
}

function Users() {
  const { user: me } = useAuth()
  const { data, error, reload } = useApi('/api/admin/users')
  const [actionError, setActionError] = useState(null)
  const [changing, setChanging] = useState(null)
  async function update(u, body) {
    try {
      await api.patch(`/api/admin/users/${u.id}`, body)
      setActionError(null)
      reload()
    } catch (err) {
      setActionError(err)
    }
  }
  return (
    <section>
      <h2 className="mb-1 font-semibold">{t("Login accounts and roles")}</h2>
      <p className="mb-3 text-sm text-ink-soft">
        {t("Admins control everything except Super Admin accounts, and only the Super Admin can appoint them. The single Accountant can record and verify money received from the 15th to the 30th of each month.")}
      </p>
      <ErrorBox error={error || actionError} />
      <Table head={['Email', 'Member', 'Role', 'Status', 'Last login', '']}>
        {(data || []).map((u) => (
          <tr key={u.id}>
            <td className="td">{u.email}</td>
            <td className="td">{u.member_name || '—'}</td>
            <td className="td">
              {u.id === me.id || (me.role !== 'super_admin' && ['super_admin', 'admin'].includes(u.role)) ? (
                ROLE_LABELS[u.role]
              ) : (
                <Select value={u.role} onChange={(e) => update(u, { role: e.target.value })} options={assignableRoles(me.role)} />
              )}
            </td>
            <td className="td">{u.is_active ? t("Active") : t("Disabled")}</td>
            <td className="td">{u.last_login_at ? dateLabel(u.last_login_at) : t("Never")}</td>
            <td className="td space-x-1 text-right">
              {u.id !== me.id && (me.role === 'super_admin' || !['super_admin', 'admin'].includes(u.role)) && (
                <button className="btn-secondary px-2 py-1" onClick={() => update(u, { is_active: !u.is_active })}>
                  {u.is_active ? t("Disable") : t("Enable")}
                </button>
              )}
              {u.id !== me.id && (me.role === 'super_admin' || !['super_admin', 'admin'].includes(u.role)) && (
                <button className="btn-secondary px-2 py-1" onClick={() => setChanging(u)}>
                  {t("Change password")}
                </button>
              )}
            </td>
          </tr>
        ))}
      </Table>
      {changing && <PasswordModal userId={changing.id} name={changing.member_name || changing.email} email={changing.email} onClose={() => setChanging(null)} />}
    </section>
  )
}

function AuditTrail() {
  const { data, error } = useApi('/api/admin/audit-logs?limit=200')
  return (
    <section>
      <h2 className="mb-2 font-semibold">{t("Audit trail (latest 200)")}</h2>
      <ErrorBox error={error} />
      <Table head={['When', 'Who', 'Action', 'Record', 'Details']}>
        {(data || []).map((a) => (
          <tr key={a.id}>
            <td className="td">{new Date(a.created_at).toLocaleString('en-GB')}</td>
            <td className="td">{a.user || t("system")}</td>
            <td className="td">{a.action.replace(/_/g, ' ')}</td>
            <td className="td">{a.entity ? `${a.entity} #${a.entity_id}` : '—'}</td>
            <td className="td max-w-md truncate font-mono text-xs" title={JSON.stringify(a.details)}>
              {a.details ? JSON.stringify(a.details) : ''}
            </td>
          </tr>
        ))}
      </Table>
    </section>
  )
}

function Reminders() {
  const [msg, setMsg] = useState(null)
  const [error, setError] = useState(null)
  async function send(kind) {
    const email = window.confirm('Also send by email? (Only works if email is set up on the server. Cancel = in-app only.)')
    try {
      const r = await api.post('/api/admin/reminders', { kind, email })
      setMsg(`Reminder sent to ${r.sent} member${r.sent === 1 ? '' : 's'}.`)
      setError(null)
    } catch (err) {
      setError(err)
    }
  }
  return (
    <section>
      <h2 className="mb-2 font-semibold">{t("Reminders")}</h2>
      <p className="mb-3 text-sm text-ink-soft">{t("Members see these under Notifications.")}</p>
      <ErrorBox error={error} />
      {msg && <p className="mb-3 text-sm text-brand-600">{msg}</p>}
      <div className="flex flex-wrap gap-2">
        <button className="btn-secondary" onClick={() => send('dues')}>
          {t("Remind members with outstanding dues")}
        </button>
        <button className="btn-secondary" onClick={() => send('booster')}>
          {t("Send booster-month reminder to everyone")}
        </button>
      </div>
    </section>
  )
}

function Backup() {
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  async function get() {
    setBusy(true)
    try {
      await download('/api/admin/backup.xlsx', `faff-backup-${new Date().toISOString().slice(0, 10)}.xlsx`)
      setError(null)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section>
      <h2 className="mb-2 font-semibold">{t("Backup")}</h2>
      <p className="mb-3 text-sm text-ink-soft">
        {t("Download every record (members, dues, payments, ledger, investments, votes, meetings, audit log) as one Excel file. Do this once a month and keep it somewhere private, e.g. a personal Google Drive folder. Passwords are never included; uploaded files are downloaded from the Documents page.")}
      </p>
      <ErrorBox error={error} />
      <button className="btn-secondary" onClick={get} disabled={busy}>
        {busy ? t("Preparing…") : t("Download full backup (.xlsx)")}
      </button>
    </section>
  )
}
