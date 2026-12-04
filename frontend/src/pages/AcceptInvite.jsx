import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ErrorBox, Field, Loading } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { t } from '../i18n/index'

export default function AcceptInvite() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const { acceptSession } = useAuth()
  const navigate = useNavigate()
  const [invite, setInvite] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!token) return setError(new Error('This link is missing its invitation code.'))
    api.get(`/api/auth/invite/${encodeURIComponent(token)}`).then(setInvite).catch(setError)
  }, [token])

  async function onSubmit(e) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    if (f.get('password') !== f.get('confirm')) return setError(new Error('Passwords do not match'))
    try {
      acceptSession(await api.post('/api/auth/accept-invite', { token, password: f.get('password') }))
      navigate('/', { replace: true })
    } catch (err) {
      setError(err)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-brand-900 p-4">
      <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
        <h1 className="mb-4 text-xl font-semibold">{t("Join Friends And Family Funding")}</h1>
        <ErrorBox error={error} />
        {!invite && !error && <Loading />}
        {invite && (
          <form onSubmit={onSubmit}>
            <p className="mb-4 text-sm text-ink-soft">
              {t("Welcome,")}{' '} <b>{invite.member_name}</b>{t(". Choose a password for")}{' '} <b>{invite.email}</b>.
            </p>
            <Field label="Password" hint="At least 10 characters.">
              <input name="password" type="password" minLength={10} className="input" autoComplete="new-password" required />
            </Field>
            <Field label="Repeat password">
              <input name="confirm" type="password" minLength={10} className="input" autoComplete="new-password" required />
            </Field>
            <button className="btn-primary w-full">{t("Create my account")}</button>
          </form>
        )}
      </div>
    </div>
  )
}
