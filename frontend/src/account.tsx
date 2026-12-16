import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, Check, Clock3, CreditCard, MapPin, Package, Truck, UserRound } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, json } from './api'
import { AddressFields, readAddress } from './checkout'
import { Empty, ErrorText, ImageBox, Loading, Modal, Pager, StatusBadge } from './components'
import { date, label, money } from './format'
import { useShop } from './state'
import type { Account, Order, Payment, SavedAddress } from './types'

export function AuthPage({ register = false }: { register?: boolean }) {
  const shop = useShop()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const next = params.get('next') ?? ''
  const destination = /^\/(?![/\\])/.test(next) && !next.includes('\\') ? next : '/account'
  if (shop.account) return <Navigate to={destination} replace />
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError(undefined)
    try {
      await shop.authenticate(register ? 'register' : 'login', Object.fromEntries(new FormData(event.currentTarget)))
      navigate(destination, { replace: true })
    } catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  return <div className="wrap page auth-page"><div className="panel auth-card"><span className="auth-icon"><UserRound size={24} /></span>
    <h1>{register ? 'Create an account' : 'Sign in'}</h1><p>{register ? 'Save addresses and follow your ShipScale orders.' : 'Access your orders, addresses, and shopping bag.'}</p>
    <form onSubmit={submit}>{register && <label>Full name<input name="name" autoComplete="name" minLength={2} maxLength={100} required /></label>}
      <label>Email address<input type="email" name="email" autoComplete="email" required /></label>
      <label>Password<input type="password" name="password" minLength={register ? 12 : 1} maxLength={128} autoComplete={register ? 'new-password' : 'current-password'} required /></label>
      {register && <small>Use at least 12 characters.</small>}
      <ErrorText error={error || shop.authError} /><button className="button primary full" disabled={busy || shop.loading}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'} <ArrowRight size={16} /></button>
    </form><p>{register ? 'Already registered? ' : 'New to ShipScale? '}<Link to={(register ? '/login' : '/register') + (next ? '?' + new URLSearchParams({ next }) : '')}>{register ? 'Sign in' : 'Create an account'}</Link></p>
  </div></div>
}
export function RequireAccount({ admin = false }: { admin?: boolean }) {
  const { account, loading } = useShop()
  const location = useLocation()
  if (loading) return <Loading />
  if (!account) return <Navigate to={'/login?' + new URLSearchParams({ next: location.pathname + location.search })} replace />
  if (admin && account.role !== 'admin') return <div className="wrap page"><Empty title="Administrator access required"><Link className="button primary" to="/">Back to storefront</Link></Empty></div>
  return <Outlet />
}
export function AccountLayout() {
  const shop = useShop()
  const navigate = useNavigate()
  const [error, setError] = useState<unknown>()
  async function signOut() {
    try { await shop.signOut(); navigate('/') } catch (failure) { setError(failure) }
  }
  return <div className="wrap page account-layout"><div className="page-heading"><h1>My account</h1></div>
    <nav className="account-tabs" aria-label="Account navigation"><NavLink end to="/account">Profile</NavLink>
      <NavLink to="/account/orders">Orders & tracking</NavLink>{shop.account?.role === 'admin' && <Link to="/admin">Operations</Link>}
      <button className="text-link" onClick={signOut}>Sign out</button></nav><ErrorText error={error} /><Outlet /></div>
}
export function ProfilePage() {
  const { account, setAccount } = useShop()
  const client = useQueryClient()
  const key = ['addresses', account?.id]
  const addressBook = useQuery({ queryKey: key, queryFn: () => api<SavedAddress[]>('/addresses') })
  const [editing, setEditing] = useState<SavedAddress | 'new' | null>(null)
  const [removing, setRemoving] = useState<SavedAddress | null>(null)
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(false)
  async function action(run: () => Promise<unknown>) {
    setBusy(true); setError(undefined)
    try { await run() } catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  return <><div className="panel profile-panel"><h2>Profile details</h2><p>{account?.email}</p>
    <form onSubmit={event => {
      event.preventDefault()
      const name = new FormData(event.currentTarget).get('name')
      setSaved(false)
      void action(async () => { setAccount(await api<Account>('/me', json('PATCH', { name }))); setSaved(true) })
    }}><label>Full name<input name="name" defaultValue={account?.name} minLength={2} maxLength={100} required /></label>
      <button className="button primary" disabled={busy}>Save profile</button>{saved && <span role="status">Profile saved</span>}</form>
    {!editing && !removing && <ErrorText error={error} />}</div>
    <section className="panel profile-panel"><div className="section-head"><h2>Address book</h2><button className="button outline" onClick={() => { setError(undefined); setEditing('new') }}>Add address</button></div>
    {addressBook.isPending && <Loading />}{addressBook.error && <ErrorText error={addressBook.error} />}
    {!addressBook.data?.length && !addressBook.isPending && <p>No saved addresses yet.</p>}
    <div className="saved-addresses">{addressBook.data?.map(address => <article key={address.id}><MapPin size={19} />
      <strong>{address.details.name}</strong><p>{address.details.street}, {address.details.city}, {address.details.region} {address.details.postal}, {address.details.country}</p>
      <div><button className="text-link" onClick={() => { setError(undefined); setEditing(address) }}>Edit</button>
        <button className="text-link remove" onClick={() => { setError(undefined); setRemoving(address) }}>Remove</button></div></article>)}</div></section>
    {editing && <Modal title={editing === 'new' ? 'New address' : 'Edit address'} close={() => setEditing(null)}>
      <form onSubmit={event => {
        event.preventDefault()
        const data = readAddress(event.currentTarget)
        void action(async () => {
          await api(editing === 'new' ? '/addresses' : '/addresses/' + editing.id, json(editing === 'new' ? 'POST' : 'PUT', data))
          await client.invalidateQueries({ queryKey: key }); setEditing(null)
        })
      }}><AddressFields initial={editing === 'new' ? { name: account?.name } : editing.details} /><ErrorText error={error} /><button className="button primary" disabled={busy}>Save address</button></form></Modal>}
    {removing && <Modal title="Remove saved address?" close={() => setRemoving(null)}><p>{removing.details.street}, {removing.details.city}</p><ErrorText error={error} />
      <button className="button primary" disabled={busy} onClick={() => action(async () => {
        await api('/addresses/' + removing.id, json('DELETE')); await client.invalidateQueries({ queryKey: key }); setRemoving(null)
      })}>Remove address</button></Modal>}
  </>
}
export function OrdersPage() {
  const [page, setPage] = useState(1)
  const { account } = useShop()
  const query = useQuery({ queryKey: ['orders', account?.id, page], queryFn: () => api<Order[]>('/orders?page=' + page) })
  if (query.isPending) return <Loading />
  if (query.error) return <ErrorText error={query.error} />
  return <><div className="section-head"><h2>Order history</h2></div>
    {!query.data.length && <Empty title={page === 1 ? 'No orders yet' : 'No more orders'}><Link className="button primary" to="/shop">Explore the collection</Link></Empty>}
    <div className="order-list">{query.data.map(order => <Link className="panel order-list-row" to={'/account/orders/' + order.id} key={order.id}>
      <Package size={23} /><span><strong>{order.number}</strong><small>{date(order.created_at)}</small></span>
      <StatusBadge value={order.status} /><strong>{money(order.total)}</strong><ArrowRight size={17} />
    </Link>)}</div><Pager page={page} more={query.data.length === 25} move={setPage} /></>
}
export function OrderPage() {
  const { orderId } = useParams()
  const { account, refreshCart } = useShop()
  const client = useQueryClient()
  const key = ['order', account?.id, orderId]
  const query = useQuery({ queryKey: key, queryFn: () => api<Order>('/orders/' + orderId), refetchInterval: 15000 })
  const [scenario, setScenario] = useState('approve')
  const [payment, setPayment] = useState<Payment | null>(null)
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const [cancel, setCancel] = useState(false)
  const attempt = useRef<{ key: string; scenario: string } | undefined>(undefined)
  if (query.isPending) return <Loading />
  if (query.error) return <ErrorText error={query.error} />
  const order = query.data
  async function act(action: 'payment' | 'cancel') {
    setBusy(true); setError(undefined)
    try {
      if (action === 'payment') {
        const storageKey = 'shipscale-payment:' + order.id + ':' + scenario
        if (attempt.current?.scenario !== scenario) attempt.current = { scenario, key: sessionStorage.getItem(storageKey) || crypto.randomUUID() }
        sessionStorage.setItem(storageKey, attempt.current.key)
        const result = await api<{ payment: Payment | null; order: Order }>('/orders/' + order.id + '/payment', json('POST', { scenario }, attempt.current.key))
        setPayment(result.payment); client.setQueryData(key, result.order); attempt.current = undefined
        sessionStorage.removeItem(storageKey)
      } else {
        client.setQueryData(key, await api<Order>('/orders/' + order.id + '/cancel', json('POST'))); setCancel(false)
      }
      await refreshCart()
    } catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  const path = ['payment_pending', 'paid', 'processing', 'shipped', 'delivered']
  const stepLabels = ['Placed', 'Paid', 'Packing', 'Shipped', 'Delivered']
  const progress = path.indexOf(order.status)
  return <div className="order-detail"><Link className="text-link back-link" to="/account/orders"><ArrowLeft size={16} /> All orders</Link>
    <div className="section-head"><div><p className="overline section-kicker">ORDER DETAILS</p><h2>{order.number}</h2><p>{date(order.created_at)}</p></div><StatusBadge value={order.status} /></div>
    {progress >= 0 && <ol className="track-steps">{stepLabels.map((name, index) => <li key={name} className={index <= progress ? 'reached' : ''} aria-current={index === progress ? 'step' : undefined}>
      <span>{index < progress ? <Check size={17} /> : index === 3 ? <Truck size={18} /> : <Package size={17} />}</span>{name}</li>)}</ol>}
    {!cancel && <ErrorText error={error} />}
    <div className="checkout-grid"><div className="panel timeline"><h2>Order activity</h2><ol>{[...order.history].reverse().map(event =>
      <li key={event.id}><span /><div><strong>{label(event.status)}</strong><p>{event.description}</p><small>{date(event.created_at)}</small></div></li>)}</ol>
      {order.shipment && <p className="tracking-number"><Truck size={18} /><strong>{order.shipment.tracking}</strong><span>{order.status === 'delivered' ? 'Delivered' : 'Estimated ' + date(order.shipment.estimated_at)}</span></p>}
    </div><div className="panel order-contents"><h2>Order summary</h2>
      {order.items.map(item => <div className="mini-item" key={item.product_id}><ImageBox name={item.name} image={item.image} /><span>{item.name}<small>Qty {item.quantity}</small></span><strong>{money(item.unit_price * item.quantity)}</strong></div>)}
      <div className="summary-total"><strong>Total</strong><strong>{money(order.total)}</strong></div>
      <p className="secure-note"><MapPin size={16} /> {order.address.street}, {order.address.city}</p></div></div>
    {order.status === 'payment_pending' && <section className="panel payment-panel"><h2>Simulated payment</h2>
      <p><Clock3 size={16} /> Inventory is held until {new Date(order.expires_at + 'Z').toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}.</p>
      <label>Payment scenario<select value={scenario} onChange={event => setScenario(event.target.value)}>
        <option value="approve">Approve payment</option><option value="decline">Decline payment</option>
        <option value="pending">Leave pending</option><option value="timeout">Simulate a timeout</option></select></label>
      {payment && <p role="status">Latest attempt <StatusBadge value={payment.status} /></p>}
      <button className="button primary" onClick={() => act('payment')} disabled={busy}><CreditCard size={18} /> {busy ? 'Submitting…' : 'Simulate payment'}</button>
    </section>}
    {(order.status === 'payment_pending' || order.status === 'paid') && <button className="button outline" onClick={() => setCancel(true)}>Cancel order</button>}
    {cancel && <Modal title="Cancel this order?" close={() => setCancel(false)}><p>Cancellation releases inventory. Approved simulated payments receive a simulated refund.</p>
      <ErrorText error={error} /><button className="button primary" disabled={busy} onClick={() => act('cancel')}>Confirm cancellation</button></Modal>}
  </div>
}
