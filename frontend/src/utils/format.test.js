import { describe, expect, it } from 'vitest'
import { bdt, labelOf, METHODS, monthLabel } from './format'

describe('bdt', () => {
  it('formats with lakh grouping and the taka sign', () => {
    expect(bdt('140000.00')).toBe('৳1,40,000')
    expect(bdt('1500.50')).toBe('৳1,500.5')
  })
  it('handles negatives and empty values', () => {
    expect(bdt('-250.00')).toBe('-৳250')
    expect(bdt(null)).toBe('—')
  })
})

describe('labels', () => {
  it('turns periods into month names', () => {
    expect(monthLabel('2026-05')).toBe('May 2026')
  })
  it('looks up option labels', () => {
    expect(labelOf(METHODS, 'bkash')).toBe('bKash')
  })
})
