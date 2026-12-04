import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, Select, Table } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, ROLE_LABELS, todayISO } from '../utils/format'
import { assignableRoles } from './Admin'
import { t } from '../i18n/index'

export default function Members() {
  const { isAdmin } = useAuth()
  const { data, error, loading, reload } = useApi('/api/members')
  const [adding, setAdding] = useState(false)

  if (loading && !data) return <Loading />
  return (
    <>
      <PageHeader
        title="Members"
        subtitle="Everyone's standing is visible to all members. Amounts count verified payments only."
        actions={isAdmin && <button className="btn-primary" onClick={() => setAdding(true)}>{t("Add member")}</button>}
      />
      <ErrorBox error={error} />
      {data && (
        <Table head={['Member', 'Joined', 'Expected', 'Paid', 'Outstanding', 'Credit', 'Pending', 'Login']}>
          {data.map((m) => (
            <tr key={m.id} className={m.status === 'inactive' ? 'opacity-50' : ''}>
              <td className="td">
                <Link to={`/members/${m.id}`} className="font-medium text-brand-600 hover:underline">
                  {m.full_name}
                </Link>
                {m.is_founding && <span className="ml-2 text-xs text-ink-faint">{t("founding")}</span>}
              </td>
              <td className="td">{dateLabel(m.joined_on)}</td>
              <td className="td tabular-nums">{bdt(m.summary.expected)}</td>
              <td className="td tabular-nums">{bdt(m.summary.paid)}</td>
              <td className="td tabular-nums">
                {Number(m.summary.outstanding) > 0 ? <Badge kind="unpaid">{bdt(m.summary.outstanding)}</Badge> : <Badge kind="paid">{t("Up to date")}</Badge>}
              </td>
              <td className="td tabular-nums">{Number(m.summary.credit) > 0 ? bdt(m.summary.credit) : '—'}</td>
              <td className="td tabular-nums">{m.summary.pending_count ? bdt(m.summary.pending_amount) : '—'}</td>
              <td className="td">{m.has_login ? ROLE_LABELS[m.role] : <span className="text-ink-faint">{t("No login")}</span>}</td>
            </tr>
          ))}
        </Table>
      )}
      {adding && (
        <AddMember
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false)
            reload()
          }}
        />
      )}
    </>
  )
}

function AddMember({ onClose, onSaved }) {
  const { user } = useAuth()
  const [error, setError] = useState(null)
  const rules = useApi('/api/admin/rules')
  // Founding members joined when contributions started; default the date to the first rule.
  const groupStart = rules.data?.[0]?.effective_from
  const [loginMode, setLoginMode] = useState('invite')

  async function onSubmit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget))
    const body = {
      full_name: f.full_name,
      phone: f.phone || null,
      email: f.email || null,
      joined_on: f.joined_on,
      is_founding: f.is_founding === 'on',
      create_login: loginMode === 'password',
      role: f.role,
    }
    if (loginMode === 'password') body.initial_password = f.initial_password
    try {
      const member = await api.post('/api/members', body)
      if (loginMode === 'invite' && f.email) {
        const inv = await api.post('/api/admin/invitations', { member_id: member.id, email: f.email, role: f.role })
        window.prompt('Send this one-time registration link to the member (it is shown only once):', inv.link)
      }
      onSaved()
    } catch (err) {
      setError(err)
    }
  }

  return (
    <Modal title="Add member" onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        <Field label="Full name">
          <input name="full_name" className="input" required minLength={2} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Phone">
            <input name="phone" className="input" placeholder="01XXXXXXXXX" />
          </Field>
          <Field label="Joined on" hint="Dues start from this month.">
            <input name="joined_on" type="date" className="input" key={groupStart} defaultValue={groupStart || todayISO()} required />
          </Field>
        </div>
        <Field label="Email">
          <input name="email" type="email" className="input" required={loginMode !== 'none'} />
        </Field>
        <label className="mb-3 flex items-center gap-2 text-sm">
          <input type="checkbox" name="is_founding" defaultChecked /> {t("Founding member")}
        </label>
        <Field label="Login account">
          <Select
            value={loginMode}
            onChange={(e) => setLoginMode(e.target.value)}
            options={[
              ['invite', 'Send a registration link'],
              ['password', 'Create now with a temporary password'],
              ['none', 'No login for now'],
            ]}
          />
        </Field>
        {loginMode !== 'none' && (
          <Field label="Role">
            <Select name="role" defaultValue="member" options={assignableRoles(user.role).reverse()} />
          </Field>
        )}
        {loginMode === 'password' && (
          <Field label="Temporary password" hint="At least 10 characters. Ask them to change it after first login.">
            <input name="initial_password" type="text" minLength={10} className="input" required />
          </Field>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Save member")}</button>
        </div>
      </form>
    </Modal>
  )
}
