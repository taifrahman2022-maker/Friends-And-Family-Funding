import { useState } from 'react'
import { api } from '../services/api'
import { ErrorBox, Field, Modal } from './ui'
import { t } from '../i18n/index'

// Easy to read out over the phone: no 0/O or 1/l look-alikes.
export function suggestPassword() {
  const chars = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789'
  const pick = new Uint32Array(12)
  crypto.getRandomValues(pick)
  const s = [...pick].map((n) => chars[n % chars.length]).join('')
  return `${s.slice(0, 4)}-${s.slice(4, 8)}-${s.slice(8)}`
}

export function PasswordFields({ value, onChange, confirm, onConfirm, show, onShow, label = 'New password' }) {
  return (
    <>
      <Field label={label} hint="At least 10 characters.">
        <div className="flex gap-2">
          <input
            className="input font-mono"
            type={show ? 'text' : 'password'}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            minLength={10}
            autoComplete="new-password"
            required
          />
          <button type="button" className="btn-secondary shrink-0 px-3" onClick={() => onShow(!show)}>
            {show ? t("Hide") : t("Show")}
          </button>
        </div>
      </Field>
      <Field label="Type it again">
        <input className="input font-mono" type={show ? 'text' : 'password'} value={confirm} onChange={(e) => onConfirm(e.target.value)} autoComplete="new-password" required />
      </Field>
      {confirm && value !== confirm && <p className="-mt-2 mb-3 text-sm text-flag-700">{t("The two passwords don't match yet.")}</p>}
    </>
  )
}

// An Admin sets a new login password for a member.
export default function PasswordModal({ userId, name, email, onClose, onSaved }) {
  const [pw, setPw] = useState('')
  const [confirm, setConfirm] = useState('')
  const [show, setShow] = useState(false)
  const [error, setError] = useState(null)
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  async function save(e) {
    e.preventDefault()
    if (pw !== confirm) return setError(new Error("The two passwords don't match"))
    setBusy(true)
    setError(null)
    try {
      await api.patch(`/api/admin/users/${userId}`, { reset_password: pw })
      setDone(true)
      onSaved?.()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title={`Change password for ${name}`} onClose={onClose}>
      {done ? (
        <>
          <p className="mb-3 text-[15px] text-ink-soft">
            {t("Password changed.")}{' '} {name} {t("has been signed out on every device. Send them the new password privately, for example on WhatsApp:")}
          </p>
          <div className="mb-4 rounded-lg bg-brand-50 p-3 font-mono text-[15px]">
            <div>{t("Login:")}{' '} {email}</div>
            <div>{t("Password:")}{' '} {pw}</div>
          </div>
          <div className="flex justify-end gap-2">
            <button className="btn-secondary" onClick={() => navigator.clipboard?.writeText(`Login: ${email}\nPassword: ${pw}`)}>
              {t("Copy")}
            </button>
            <button className="btn-primary" onClick={onClose}>
              {t("Done")}
            </button>
          </div>
        </>
      ) : (
        <form onSubmit={save}>
          <ErrorBox error={error} />
          <p className="mb-3 text-sm text-ink-soft">{t("Login email:")}{' '} {email}</p>
          <PasswordFields value={pw} onChange={setPw} confirm={confirm} onConfirm={setConfirm} show={show} onShow={setShow} />
          <button
            type="button"
            className="mb-4 text-sm text-brand-600 underline"
            onClick={() => {
              const s = suggestPassword()
              setPw(s)
              setConfirm(s)
              setShow(true)
            }}
          >
            {t("Suggest a strong password")}
          </button>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={onClose}>
              {t("Cancel")}
            </button>
            <button className="btn-primary" disabled={busy || pw.length < 10 || pw !== confirm}>
              {busy ? t("Saving…") : t("Change password")}
            </button>
          </div>
        </form>
      )}
    </Modal>
  )
}
