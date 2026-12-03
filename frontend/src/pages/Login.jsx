import { useState } from 'react'
import { ErrorBox, Field } from '../components/ui'
import { useAuth } from '../services/auth'

export default function Login() {
  const { login } = useAuth()
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    setBusy(true)
    setError(null)
    try {
      await login(f.get('email'), f.get('password'))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-brand-900 p-4">
      <form onSubmit={onSubmit} className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
        <h1 className="text-xl font-semibold text-slate-900">Friends And Family Funding</h1>
        <p className="mb-5 mt-1 text-sm text-slate-500">Private group finances. Members only.</p>
        <ErrorBox error={error} />
        <Field label="Email">
          <input name="email" type="email" className="input" autoComplete="username" required />
        </Field>
        <Field label="Password">
          <input name="password" type="password" className="input" autoComplete="current-password" required />
        </Field>
        <button className="btn-primary mt-2 w-full" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <p className="mt-4 text-xs text-slate-500">New member? Use the invitation link the Super Admin sent you.</p>
      </form>
    </div>
  )
}
