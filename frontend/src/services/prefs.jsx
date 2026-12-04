import { Chart as ChartJS } from 'chart.js'
import { createContext, Fragment, useCallback, useContext, useEffect, useState } from 'react'
import { getLang, setLangValue, t as translate } from '../i18n/index'

const PrefsContext = createContext(null)

function read(key, fallback) {
  try {
    return localStorage.getItem(key) || fallback
  } catch {
    return fallback
  }
}

function applyTheme(theme) {
  const dark = theme === 'dark' || (theme === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.toggle('dark', dark)
  // chart text and grid lines follow the theme
  ChartJS.defaults.color = dark ? '#B0C0B7' : '#4A5A53'
  ChartJS.defaults.borderColor = dark ? 'rgba(169,208,187,0.12)' : 'rgba(15,76,58,0.08)'
  return dark
}

// Theme (light / dark / follow the phone) and language (English / Bangla), remembered per device.
export function PrefsProvider({ children }) {
  const [theme, setThemeState] = useState(() => read('faff_theme', 'system'))
  const [lang, setLangState] = useState(getLang)
  const [isDark, setIsDark] = useState(() => applyTheme(read('faff_theme', 'system')))

  useEffect(() => {
    setIsDark(applyTheme(theme))
    if (theme !== 'system') return
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = () => setIsDark(applyTheme('system'))
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [theme])

  const setTheme = useCallback((value) => {
    try {
      localStorage.setItem('faff_theme', value)
    } catch {
      /* not remembered on this device */
    }
    setThemeState(value)
  }, [])

  const setLang = useCallback((value) => {
    setLangValue(value)
    setLangState(value)
  }, [])

  // `lang` in the dependency of t makes every component using it re-render on a language switch
  const t = useCallback((text, vars) => translate(text, vars), [lang]) // eslint-disable-line react-hooks/exhaustive-deps

  // keyed on the language: switching redraws every page in the new language
  return (
    <PrefsContext.Provider value={{ theme, setTheme, isDark, lang, setLang, t }}>
      <Fragment key={lang}>{children}</Fragment>
    </PrefsContext.Provider>
  )
}

export const usePrefs = () => useContext(PrefsContext)
export const useT = () => useContext(PrefsContext).t

// Small switches used in the menu and on the login page.
export function PrefSwitches({ compact = false, tone = 'dark' }) {
  const { theme, setTheme, lang, setLang, isDark } = usePrefs()
  const ring = tone === 'dark' ? 'text-brand-100 ring-white/25 hover:bg-white/10' : 'text-ink-soft ring-brand-200 hover:bg-brand-50'
  const nextTheme = theme === 'system' ? (isDark ? 'light' : 'dark') : theme === 'dark' ? 'light' : 'dark'
  return (
    <div className="flex flex-wrap gap-2 text-sm">
      <button
        type="button"
        onClick={() => setLang(lang === 'bn' ? 'en' : 'bn')}
        className={`rounded-lg px-2.5 py-1 font-semibold ring-1 ${ring}`}
        aria-label={lang === 'bn' ? 'Switch to English' : 'বাংলায় দেখুন'}
      >
        {lang === 'bn' ? 'English' : 'বাংলা'}
      </button>
      <button
        type="button"
        onClick={() => setTheme(nextTheme)}
        className={`rounded-lg px-2.5 py-1 ring-1 ${ring}`}
        aria-label={isDark ? 'Use light theme' : 'Use dark theme'}
        title={isDark ? translate('Light') : translate('Dark')}
      >
        <span aria-hidden="true">{isDark ? '☀' : '☾'}</span>
        {!compact && <span className="ml-1.5">{isDark ? translate('Light') : translate('Dark')}</span>}
      </button>
    </div>
  )
}
