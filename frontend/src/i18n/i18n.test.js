import { afterEach, describe, expect, it } from 'vitest'
import { bdt, labelOf, METHODS, monthLabel } from '../utils/format'
import bn from './bn'
import { setLangValue, t } from './index'

afterEach(() => setLangValue('en'))

describe('Bangla', () => {
  it('translates known text and keeps unknown text in English', () => {
    setLangValue('bn')
    expect(t('Dashboard')).toBe('ড্যাশবোর্ড')
    expect(t('Something new')).toBe('Something new')
    expect(labelOf(METHODS, 'bkash')).toBe('বিকাশ')
  })

  it('fills in placeholders in the translated sentence', () => {
    setLangValue('bn')
    expect(t('For {month}', { month: 'জুন ২০২৬' })).toBe('জুন ২০২৬-এর জন্য')
  })

  it('shows amounts and months in Bangla digits', () => {
    setLangValue('bn')
    expect(bdt('140000.00')).toBe('৳১,৪০,০০০')
    expect(monthLabel('2026-06')).toMatch(/২০২৬/)
  })

  it('every translation keeps the same placeholders as the English text', () => {
    for (const [en, bangla] of Object.entries(bn)) {
      const want = (en.match(/\{\w+\}/g) || []).sort().join()
      const got = (bangla.match(/\{\w+\}/g) || []).sort().join()
      expect(got, en).toBe(want)
    }
  })

  it('is English by default', () => {
    expect(t('Dashboard')).toBe('Dashboard')
    expect(bdt('1000')).toBe('৳1,000')
  })
})
