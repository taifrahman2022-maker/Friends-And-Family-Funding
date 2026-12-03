import { useState } from 'react'
import { PasswordFields } from '../components/PasswordModal'
import { ErrorBox, Field, PageHeader } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { ROLE_LABELS } from '../utils/format'

export default function Account() {
  const { user, acceptSession } = useAuth()
  const [current, setCurrent] = useState('')
  const [pw, setPw] = useState('')
  const [confirm, setConfirm] = useState('')
  const [show, setShow] = useState(false)
  const [error, setError] = useState(null)
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  async function save(e) {
    e.preventDefault()
    if (pw !== confirm) return setError(new Error("The two new passwords don't match"))
    setBusy(true)
    setError(null)
    try {
      const r = await api.post('/api/auth/change-password', { current_password: current, new_password: pw })
      acceptSession(r) // stay signed in here; other devices are signed out
      setDone(true)
      setCurrent('')
      setPw('')
      setConfirm('')
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader title="My account" />
      <div className="grid gap-5 lg:grid-cols-2">
        <section className="card">
          <h2 className="mb-3 text-lg font-bold text-brand-800">{user.member_name || user.email}</h2>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-[15px]">
            <dt className="text-ink-soft">Login email</dt>
            <dd>{user.email}</dd>
            <dt className="text-ink-soft">Role</dt>
            <dd>{ROLE_LABELS[user.role]}</dd>
          </dl>
          <p className="mt-4 text-sm text-ink-faint">To change your name, phone or email, ask an Admin.</p>
        </section>

        <form className="card" onSubmit={save}>
          <h2 className="mb-3 text-lg font-bold text-brand-800">Change password</h2>
          <ErrorBox error={error} />
          {done && (
            <p className="mb-3 rounded-lg bg-brand-50 px-3 py-2 text-[15px] text-brand-800">
              Password changed. You stay signed in here; other phones and computers will ask you to log in again.
            </p>
          )}
          <Field label="Current password">
            <input className="input" type={show ? 'text' : 'password'} value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" required />
          </Field>
          <PasswordFields value={pw} onChange={setPw} confirm={confirm} onConfirm={setConfirm} show={show} onShow={setShow} />
          <button className="btn-primary w-full" disabled={busy || pw.length < 10 || pw !== confirm || !current}>
            {busy ? 'Saving…' : 'Change my password'}
          </button>
        </form>
      </div>
    </>
  )
}
