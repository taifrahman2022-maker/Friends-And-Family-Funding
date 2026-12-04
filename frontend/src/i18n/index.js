import bn from './bn'

// The current language lives here so plain helpers (amount and date formatting) can read it too.
let current = 'en'
try {
  current = localStorage.getItem('faff_lang') === 'bn' ? 'bn' : 'en'
} catch {
  /* storage blocked: stay in English */
}

export const getLang = () => current
export const setLangValue = (lang) => {
  current = lang === 'bn' ? 'bn' : 'en'
  try {
    localStorage.setItem('faff_lang', current)
  } catch {
    /* not remembered on this device */
  }
  if (typeof document !== 'undefined') document.documentElement.lang = current
}

// t('Hello {name}', { name }) → translated text, or the English text if there is no translation.
export function t(text, vars) {
  if (typeof text !== 'string') return text
  let out = current === 'bn' && bn[text] ? bn[text] : text
  if (vars)
    out = out.replace(/\{(\w+)\}/g, (_, k) => {
      const v = vars[k]
      if (v === undefined || v === null) return `{${k}}`
      return typeof v === 'number' && current === 'bn' ? new Intl.NumberFormat('bn-BD', { useGrouping: false }).format(v) : v
    })
  return out
}

export const locale = () => (current === 'bn' ? 'bn-BD' : 'en-GB')
