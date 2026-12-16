import { describe, expect, it } from 'vitest'
import { date, money, sumCart } from './format'

describe('commerce display', () => {
  it('formats cents and signed refunds without rounding errors', () => {
    expect(money(102)).toBe('$1.02')
    expect(money(-8999)).toBe('-$89.99')
  })
  it('keeps date-only reporting buckets stable across time zones', () => {
    expect(date('2026-12-16')).toBe('Dec 16, 2026')
  })
  it('sums guest quantities in integer cents', () => {
    expect(sumCart([{ product_id: 'product', slug: 'product', name: 'Product', image: '', price: 1999,
      quantity: 3, active: true, available: 5 }]).total).toBe(5997)
  })
})
