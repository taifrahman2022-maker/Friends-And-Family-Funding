import { createElement, Fragment } from 'react'
import { getLang, t } from './index'

// Like t(), but the {placeholders} may be React elements (bold amounts, dates), so whole sentences
// can be translated with their word order, e.g. tr('{amount} received in {month}', { amount: <b>…</b>, month }).
export function tr(text, vars = {}) {
  return t(text)
    .split(/(\{\w+\})/)
    .map((part, i) => {
      const m = part.match(/^\{(\w+)\}$/)
      if (!m || !(m[1] in vars)) return part
      const v = vars[m[1]]
      const shown = typeof v === 'number' && getLang() === 'bn' ? new Intl.NumberFormat('bn-BD', { useGrouping: false }).format(v) : v
      return createElement(Fragment, { key: i }, shown)
    })
}
