import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, json, restoreSession, setSession, watchSession, type Session } from './api'
import { message, readGuestCart, sumCart } from './format'
import type { Account, Cart, CartItem, Product } from './types'

type ShopState = {
  account: Account | null; loading: boolean; authError: string; cart: Cart; cartError: string
  authenticate: (path: 'login' | 'register', data: object) => Promise<Account>
  signOut: () => Promise<void>; change: (item: CartItem, quantity: number) => Promise<void>
  setAccount: (account: Account) => void; refreshCart: () => Promise<void>
}
const Context = createContext<ShopState | null>(null)
const guestKey = ['guest-bag']

export function ShopProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient()
  const [account, setAccount] = useState<Account | null>(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState('')
  const [mergeError, setMergeError] = useState('')
  const { data: guest = [] } = useQuery({ queryKey: guestKey, queryFn: readGuestCart, initialData: readGuestCart, staleTime: Infinity })
  const cartKey = ['cart', account?.id]
  const server = useQuery({ queryKey: cartKey, queryFn: () => api<Cart>('/cart'), enabled: Boolean(account) })
  const cart = account ? server.data ?? sumCart([]) : sumCart(guest)
  useEffect(() => {
    const release = watchSession(setAccount)
    restoreSession().catch(error => setAuthError(message(error))).finally(() => setLoading(false))
    return release
  }, [])

  function persistGuest(items: CartItem[]) {
    client.setQueryData(guestKey, items)
    localStorage.setItem('shipscale-bag', JSON.stringify(items))
  }

  async function authenticate(path: 'login' | 'register', data: object) {
    const session = await api<Session>('/auth/' + path, json('POST', data))
    setSession(session)
    setAuthError('')
    setMergeError('')
    const items = readGuestCart()
    if (items.length) {
      try {
        let synced = await api<Cart>('/cart')
        for (const item of items) {
          try {
            const existing = synced.items.find(row => row.product_id === item.product_id)?.quantity ?? 0
            synced = await api<Cart>('/cart/' + item.product_id, json('PUT', { quantity: Math.min(99, existing + item.quantity) }))
            persistGuest(readGuestCart().filter(row => row.product_id !== item.product_id))
          } catch (error) {
            setMergeError('Some items stayed in your guest bag. ' + message(error))
          }
        }
        client.setQueryData(['cart', session.account.id], synced)
      } catch (error) {
        setMergeError(message(error))
      }
    }
    return session.account
  }

  async function signOut() {
    await api('/auth/logout', json('POST'))
    setSession(null)
    client.removeQueries({ predicate: query => ['cart', 'orders', 'order', 'admin', 'addresses'].includes(String(query.queryKey[0])) })
  }

  async function change(item: CartItem, quantity: number) {
    if (account) {
      const updated = await api<Cart>('/cart/' + item.product_id, json('PUT', { quantity }))
      client.setQueryData(cartKey, updated)
    } else {
      if (quantity > item.available || quantity > 99) throw new Error('There are insufficient units available.')
      const latest = readGuestCart()
      const next = latest.filter(row => row.product_id !== item.product_id)
      if (quantity > 0) next.push({ ...item, quantity })
      persistGuest(next)
    }
  }

  const refreshCart = async () => {
    await Promise.all([client.invalidateQueries({ queryKey: ['cart'] }), client.invalidateQueries({ queryKey: ['catalog'] }),
      client.invalidateQueries({ queryKey: ['product'] }), client.invalidateQueries({ queryKey: ['orders'] })])
  }
  return <Context.Provider value={{ account, loading, authError, cart, cartError: server.error ? message(server.error) : mergeError,
    change, authenticate, signOut, setAccount, refreshCart }}>{children}</Context.Provider>
}

export function useShop() {
  const shop = useContext(Context)
  if (!shop) throw new Error('Missing shop context')
  return shop
}

export function toCartItem(product: Product): CartItem {
  return { product_id: product.id, slug: product.slug, name: product.name, image: product.image,
    price: product.price, active: product.active, available: product.available, quantity: 1 }
}
