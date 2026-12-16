import type { Cart, CartItem } from './types'

export const money = (cents: number) => new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD',
}).format(cents / 100)

export const date = (value: string) => new Intl.DateTimeFormat('en-US', {
  month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC',
}).format(new Date(value.length === 10 ? value : /(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : value + 'Z'))

export const label = (value: string) => value.replaceAll('_', ' ').replace(/(^|\s)\S/g, letter => letter.toUpperCase())
export const message = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Please try again.'
export const sumCart = (items: CartItem[]): Cart => ({ items, total: items.reduce((total, item) => total + item.price * item.quantity, 0) })

export function readGuestCart(): CartItem[] {
  try {
    const raw = JSON.parse(localStorage.getItem('shipscale-bag') ?? '[]')
    return Array.isArray(raw) ? raw.filter(item => item && typeof item.product_id === 'string' &&
      Number.isInteger(item.quantity) && item.quantity > 0 && item.quantity <= 99) : []
  } catch {
    return []
  }
}
