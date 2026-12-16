import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, Check, CreditCard, LockKeyhole, Minus, Plus, ShoppingBag, Trash2, Truck } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { api, ApiError, json } from './api'
import { Empty, ErrorText, ImageBox, Loading } from './components'
import { money } from './format'
import { useShop } from './state'
import type { Address, Cart, CartItem, Order, SavedAddress } from './types'

const fields: { key: keyof Address; title: string; auto: string; max: number }[] = [
  { key: 'name', title: 'Full name', auto: 'name', max: 100 },
  { key: 'street', title: 'Street address', auto: 'street-address', max: 160 },
  { key: 'city', title: 'City', auto: 'address-level2', max: 100 },
  { key: 'region', title: 'State or region', auto: 'address-level1', max: 100 },
  { key: 'postal', title: 'Postal code', auto: 'postal-code', max: 20 },
  { key: 'country', title: 'Country', auto: 'country-name', max: 70 },
]
export function AddressFields({ initial }: { initial?: Partial<Address> }) {
  return <div className="address-fields">{fields.map(({ key, title, auto, max }) =>
    <label key={key} className={key === 'name' || key === 'street' ? 'wide' : ''}>{title}
      <input name={key} defaultValue={initial?.[key]} required autoComplete={auto} minLength={key === 'street' ? 3 : 2} maxLength={max} />
    </label>)}</div>
}
export function readAddress(form: HTMLFormElement): Address {
  const data = new FormData(form)
  return Object.fromEntries(fields.map(({ key }) => [key, String(data.get(key) ?? '').trim()])) as Address
}

function Summary({ cart, children }: { cart: Cart; children: React.ReactNode }) {
  return <aside className="summary panel"><h2>Order summary</h2><dl><div><dt>Subtotal</dt><dd>{money(cart.total)}</dd></div>
    <div><dt>Standard shipping</dt><dd>Free</dd></div><div className="summary-total"><dt>Total</dt><dd>{money(cart.total)}</dd></div></dl>
    {children}<p className="secure-note"><LockKeyhole size={15} /> Simulated checkout</p></aside>
}

export function CartPage() {
  const { cart, cartError, change, loading } = useShop()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  async function update(item: CartItem, quantity: number) {
    setBusy(true); setError(undefined)
    try { await change(item, quantity) } catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  return <div className="wrap page checkout-page"><Link className="text-link back-link" to="/shop"><ArrowLeft size={16} /> Continue shopping</Link>
    <div className="page-heading"><h1>Shopping bag</h1><p>{cart.items.reduce((sum, item) => sum + item.quantity, 0)} items in your bag</p></div>
    <ErrorText error={cartError || error} />
    {loading ? <Loading /> : cart.items.length ? <div className="checkout-grid"><div className="cart-lines">
      {cart.items.map(item => <article className="cart-line" key={item.product_id}><ImageBox name={item.name} image={item.image} />
        <div><Link to={'/product/' + item.slug}><h3>{item.name}</h3></Link><p>{money(item.price)} each</p>
          {(!item.active || item.quantity > item.available) && <p className="error">Update quantity or remove this item.</p>}
          <button className="text-link remove" disabled={busy} onClick={() => update(item, 0)}><Trash2 size={14} /> Remove</button></div>
        <div className="quantity-control"><button aria-label={'Decrease ' + item.name} disabled={busy || item.quantity <= 1} onClick={() => update(item, item.quantity - 1)}><Minus size={15} /></button>
          <span>{item.quantity}</span><button aria-label={'Increase ' + item.name} disabled={busy || item.quantity >= Math.min(item.available, 99)} onClick={() => update(item, item.quantity + 1)}><Plus size={15} /></button></div>
        <strong>{money(item.quantity * item.price)}</strong></article>)}</div>
      <Summary cart={cart}><Link className="button primary full" to="/checkout">Continue to checkout <ArrowRight size={17} /></Link></Summary>
    </div> : <Empty title="Your bag is empty"><Link className="button primary" to="/shop"><ShoppingBag size={17} /> Browse the collection</Link></Empty>}
  </div>
}
export function CheckoutPage() {
  const shop = useShop()
  const navigate = useNavigate()
  const [selected, setSelected] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const request = useRef<{ address: string; key: string } | undefined>(undefined)
  const addresses = useQuery({ queryKey: ['addresses', shop.account?.id], queryFn: () => api<SavedAddress[]>('/addresses'), enabled: Boolean(shop.account) })
  if (shop.loading) return <Loading />
  if (!shop.account) return <Navigate replace to="/login?next=/checkout" />
  const account = shop.account
  const stored = sessionStorage.getItem('shipscale-checkout:' + account.id)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError(undefined)
    const address = readAddress(event.currentTarget)
    const fingerprint = JSON.stringify(address)
    if (!request.current || request.current.address !== fingerprint) {
      request.current = { address: fingerprint, key: stored || crypto.randomUUID() }
      sessionStorage.setItem('shipscale-checkout:' + account.id, request.current.key)
    }
    try {
      const order = await api<Order>('/orders', json('POST', address, request.current.key))
      sessionStorage.removeItem('shipscale-checkout:' + account.id)
      navigate('/account/orders/' + order.id)
      void shop.refreshCart()
    } catch (failure) {
      if (failure instanceof ApiError && failure.status > 0 && failure.status < 500) {
        request.current = undefined
        sessionStorage.removeItem('shipscale-checkout:' + account.id)
      }
      setError(failure); setBusy(false)
    }
  }
  return <div className="wrap page checkout-page"><Link className="text-link back-link" to="/cart"><ArrowLeft size={16} /> Back to bag</Link>
    <div className="page-heading"><h1>Checkout</h1><p>Review your delivery details before the simulated payment.</p></div>
    <div className="checkout-steps"><span><Check size={15} /> Bag</span><span className="current"><Truck size={16} /> Delivery</span><span><CreditCard size={17} /> Payment</span></div>
    {!shop.cart.items.length && !stored ? <Empty title="Your bag is empty"><Link className="button primary" to="/shop">Shop all</Link></Empty>
      : <div className="checkout-grid"><form className="panel checkout-form" id="delivery" onSubmit={submit}><h2>Delivery address</h2>
        {addresses.data?.length ? <label>Saved address<select value={selected} onChange={event => setSelected(event.target.value)}>
          <option value="">Enter an address</option>{addresses.data.map(address => <option key={address.id} value={address.id}>{address.details.street}, {address.details.city}</option>)}</select></label> : null}
        <AddressFields key={selected} initial={addresses.data?.find(address => address.id === selected)?.details ?? { name: account.name }} />
        <ErrorText error={addresses.error || error} /></form>
        <Summary cart={shop.cart}><button form="delivery" className="button primary full" disabled={busy}>{busy ? 'Reserving…' : 'Reserve and continue'} <ArrowRight size={17} /></button></Summary>
      </div>}
  </div>
}
