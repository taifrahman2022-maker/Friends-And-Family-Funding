import { useState } from 'react'
import { PasswordFields } from '../components/PasswordModal'
import { ErrorBox, Field, PageHeader } from '../components/ui'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { ROLE_LABELS } from '../utils/format'
import { t } from '../i18n/index'
import { usePrefs } from '../services/prefs'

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
            <dt className="text-ink-soft">{t('Login email')}</dt>
            <dd>{user.email}</dd>
            <dt className="text-ink-soft">{t('Role')}</dt>
            <dd>{ROLE_LABELS[user.role]}</dd>
          </dl>
          <p className="mt-4 text-sm text-ink-faint">{t('To change your name, phone or email, ask an Admin.')}</p>
          <div className="stitch my-5" />
          <Appearance />
        </section>

        <form className="card" onSubmit={save}>
          <h2 className="mb-3 text-lg font-bold text-brand-800">{t('Change password')}</h2>
          <ErrorBox error={error} />
          {done && (
            <p className="mb-3 rounded-lg bg-brand-50 px-3 py-2 text-[15px] text-brand-800">
              {t('Password changed. You stay signed in here; other phones and computers will ask you to log in again.')}
            </p>
          )}
          <Field label="Current password">
            <input className="input" type={show ? 'text' : 'password'} value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" required />
          </Field>
          <PasswordFields value={pw} onChange={setPw} confirm={confirm} onConfirm={setConfirm} show={show} onShow={setShow} />
          <button className="btn-primary w-full" disabled={busy || pw.length < 10 || pw !== confirm || !current}>
            {busy ? t('Saving…') : t('Change my password')}
          </button>
        </form>
      </div>
    </>
  )
}

function Appearance() {
  const { theme, setTheme, lang, setLang } = usePrefs()
  const pill = (on) => `rounded-lg px-3 py-1.5 text-sm font-semibold ring-1 ${on ? 'bg-brand-700 text-white ring-brand-700' : 'text-ink-soft ring-brand-200 hover:bg-brand-50'}`
  return (
    <div>
      <h3 className="mb-3 text-[15px] font-bold">{t('Appearance and language')}</h3>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="w-20 text-sm text-ink-soft">{t('Theme')}</span>
        {[
          ['light', 'Light'],
          ['dark', 'Dark'],
          ['system', 'Auto'],
        ].map(([k, l]) => (
          <button key={k} type="button" className={pill(theme === k)} onClick={() => setTheme(k)} aria-pressed={theme === k}>
            {t(l)}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="w-20 text-sm text-ink-soft">{t('Language')}</span>
        <button type="button" className={pill(lang === 'en')} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>
          English
        </button>
        <button type="button" className={pill(lang === 'bn')} onClick={() => setLang('bn')} aria-pressed={lang === 'bn'}>
          বাংলা
        </button>
      </div>
    </div>
  )
}
