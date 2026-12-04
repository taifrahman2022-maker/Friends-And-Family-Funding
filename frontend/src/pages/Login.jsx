import { useState } from 'react'
import { ErrorBox, Field } from '../components/ui'
import Logo from '../components/Logo'
import { useAuth } from '../services/auth'
import { t } from '../i18n/index'
import { PrefSwitches } from '../services/prefs'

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
    <div className="flex min-h-screen items-center justify-center bg-brand-800 p-4" style={{ backgroundImage: 'var(--stitch-bg)' }}>
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <Logo tile size={88} className="rounded-2xl" />
          <h1 className="mt-4 text-3xl font-bold text-white">{t('Friends And Family Funding')}</h1>
          <p className="mt-1 text-marigold-400">{t('Ten members. One shared purse.')}</p>
          <div className="mt-4">
            <PrefSwitches />
          </div>
        </div>
        <form onSubmit={onSubmit} className="rounded-2xl bg-white p-6 shadow-2xl">
          <ErrorBox error={error} />
          <Field label="Email">
            <input name="email" type="email" className="input" autoComplete="username" required />
          </Field>
          <Field label="Password">
            <input name="password" type="password" className="input" autoComplete="current-password" required />
          </Field>
          <button className="btn-primary mt-2 w-full py-2.5 text-base" disabled={busy}>
            {busy ? t('Signing in…') : t('Sign in')}
          </button>
          <div className="stitch my-5" />
          <p className="text-center text-sm text-ink-faint">{t('New member? Open the invitation link the Admin sent you.')}</p>
        </form>
      </div>
    </div>
  )
}
