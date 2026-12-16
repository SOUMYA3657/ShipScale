import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, ArrowUpRight, ListFilter, Package } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, json } from './api'
import { ErrorText, Loading, Modal, Pager, StatusBadge } from './components'
import { date, label, money } from './format'
import type { Account, Order, Payment } from './types'

function Heading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return <div className="admin-heading"><div><h1>{title}</h1><p>{description}</p></div>{children}</div>
}
function Table({ headers, children, count }: { headers: string[]; children: ReactNode; count: number }) {
  return <div className="table-scroll"><table><thead><tr>{headers.map(item => <th key={item} scope="col">{item}</th>)}</tr></thead>
    <tbody>{count ? children : <tr><td colSpan={headers.length} className="table-empty">No matching records.</td></tr>}</tbody></table></div>
}
const nextSteps: Record<string, string[]> = {
  payment_pending: ['cancelled'], paid: ['processing', 'cancelled'], processing: ['shipped', 'cancelled'], shipped: ['delivered'],
}

export function OrdersAdmin() {
  const [params, setParams] = useSearchParams()
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [pending, setPending] = useState<string>()
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const client = useQueryClient()
  const key = ['admin', 'orders', page, status]
  const query = useQuery({ queryKey: key, queryFn: () => api<Order[]>('/admin/orders?' + new URLSearchParams({ page: String(page), status })) })
  const focused = query.data?.find(order => order.id === params.get('focus'))
  const focus = (order?: Order) => { setError(undefined); setPending(undefined); setParams(order ? { focus: order.id } : {}) }
  async function change(order: Order, target: string) {
    setBusy(true); setError(undefined)
    try {
      const result = await api<Order>('/admin/orders/' + order.id, json('PATCH', { status: target }))
      client.setQueryData<Order[]>(key, old => old?.map(item => item.id === order.id ? { ...result, customer: order.customer } : item))
      await client.invalidateQueries({ queryKey: ['admin'] })
      setPending(undefined)
    } catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  return <><Heading title="Orders" description="Review customer orders and update fulfillment." />
    <section className="panel ops-card"><div className="table-tools"><ListFilter size={18} /><label className="filter-label">Status
      <select value={status} onChange={event => { focus(); setStatus(event.target.value); setPage(1) }}>
        <option value="">All statuses</option>{['payment_pending', 'paid', 'processing', 'shipped', 'delivered', 'failed', 'cancelled'].map(value =>
          <option key={value} value={value}>{label(value)}</option>)}</select></label></div>
      {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
      {query.data && <><Table headers={['Order', 'Customer', 'Date', 'Status', 'Total', 'Action']} count={query.data.length}>{query.data.map(order =>
        <tr key={order.id}><td><strong>{order.number}</strong></td><td>{order.customer}</td><td>{date(order.created_at)}</td><td><StatusBadge value={order.status} /></td>
          <td>{money(order.total)}</td><td><button className="text-link" onClick={() => focus(order)}>View order <ArrowUpRight size={14} /></button></td></tr>)}</Table>
      <Pager page={page} more={query.data.length === 25} move={value => { focus(); setPage(value) }} /></>}</section>
    {focused && <Modal title={focused.number} close={() => focus()}><div className="section-head"><h3>{focused.customer}</h3><StatusBadge value={focused.status} /></div>
      <p>{focused.address.street}, {focused.address.city}</p>
      {focused.items.map(item => <div className="inventory-stat" key={item.product_id}><span><Package size={16} /> {item.name} × {item.quantity}</span><strong>{money(item.unit_price * item.quantity)}</strong></div>)}
      {focused.shipment && <p>Tracking {focused.shipment.tracking}</p>}
      <ol className="admin-events">{focused.history.map(event => <li key={event.id}>{event.description} <small>{date(event.created_at)}</small></li>)}</ol>
      <ErrorText error={error} />
      {pending ? <div className="dialog-actions"><p>Set order status to {label(pending).toLowerCase()}?</p>
        <button className="button primary" disabled={busy} onClick={() => change(focused, pending)}>Confirm update</button>
        <button className="button outline" onClick={() => setPending(undefined)} disabled={busy}>Go back</button></div>
        : <div className="dialog-actions">{(nextSteps[focused.status] ?? []).map(step => <button key={step} className="button outline" onClick={() => setPending(step)}>{step === 'cancelled' ? 'Cancel order' : 'Mark ' + label(step).toLowerCase()}</button>)}</div>}
    </Modal>}</>
}
export function PaymentsAdmin() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const query = useQuery({ queryKey: ['admin', 'payments', status, page], queryFn: () => api<Payment[]>('/admin/payments?' + new URLSearchParams({ page: String(page), status })) })
  return <><Heading title="Payments" description="Monitor simulated payments, retries, declines, and refunds." />
    <section className="panel ops-card"><div className="table-tools"><ListFilter size={18} /><label className="filter-label">Status <select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
      <option value="">All statuses</option>{['succeeded', 'pending', 'failed', 'timeout', 'refunded', 'expired', 'superseded'].map(item => <option key={item} value={item}>{label(item)}</option>)}</select></label></div>
    {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
    {query.data && <><Table headers={['Transaction', 'Type', 'Date', 'Status', 'Amount']} count={query.data.length}>{query.data.map(payment =>
      <tr key={payment.id}><td title={payment.id}><strong>{payment.id.slice(0, 12).toUpperCase()}</strong></td><td>{payment.label}</td><td>{date(payment.created_at)}</td>
        <td><StatusBadge value={payment.status} /></td><td>{money(payment.amount)}</td></tr>)}</Table>
      <Pager page={page} more={query.data.length === 25} move={setPage} /></>}</section></>
}
type Customer = Account & { active: boolean; created_at: string }
export function CustomersAdmin() {
  const [page, setPage] = useState(1)
  const [target, setTarget] = useState<Customer>()
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const client = useQueryClient()
  const query = useQuery({ queryKey: ['admin', 'customers', page], queryFn: () => api<Customer[]>('/admin/customers?page=' + page) })
  async function change(customer: Customer) {
    setBusy(true)
    try {
      await api('/admin/customers/' + customer.id, json('PATCH', { active: !customer.active }))
      await client.invalidateQueries({ queryKey: ['admin', 'customers'] }); setTarget(undefined)
    } catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  return <><Heading title="Customers" description="Review accounts and manage store access." /><section className="panel ops-card">
    {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
    {query.data && <><Table headers={['Name', 'Email', 'Joined', 'Status', 'Action']} count={query.data.length}>{query.data.map(customer =>
      <tr key={customer.id}><td><strong>{customer.name}</strong></td><td>{customer.email}</td><td>{date(customer.created_at)}</td>
        <td><StatusBadge value={customer.active ? 'active' : 'disabled'} /></td><td><button className="text-link" onClick={() => { setError(undefined); setTarget(customer) }}>
          {customer.active ? 'Disable' : 'Enable'}</button></td></tr>)}</Table><Pager page={page} more={query.data.length === 25} move={setPage} /></>}</section>
    {target && <Modal title={target.active ? 'Disable account?' : 'Enable account?'} close={() => setTarget(undefined)}><p>{target.name} · {target.email}</p>
      <ErrorText error={error} /><button className="button primary" disabled={busy} onClick={() => change(target)}>{target.active ? 'Disable account' : 'Enable account'}</button></Modal>}</>
}
type Health = { database: string; cache: string; delivery_mode: string; queue: Record<string, number>
  failed: { id: string; topic: string; created_at: string; attempts: number; error: string }[] }
export function SystemHealth() {
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const query = useQuery({ queryKey: ['admin', 'health'], queryFn: () => api<Health>('/admin/health'), refetchInterval: 15000 })
  async function retry(id: string) {
    setBusy(true); setError(undefined)
    try { await api('/admin/tasks/' + id + '/retry', json('POST')); await query.refetch() }
    catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  return <><Heading title="System health" description="Inspect database readiness, catalog caching, and outbox delivery.">
    <button className="button outline" onClick={() => query.refetch()} disabled={query.isFetching}><Activity size={17} /> Refresh</button></Heading>
    {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
    {query.data && <><div className="metric-grid">
      <article className="panel metric"><p>Database</p><StatusBadge value={query.data.database} /></article>
      <article className="panel metric"><p>Catalog cache</p><StatusBadge value={query.data.cache} /></article>
      <article className="panel metric"><p>Delivery mode</p><h3>{query.data.delivery_mode}</h3></article>
      <article className="panel metric"><p>Outbox backlog</p><strong>{(query.data.queue.pending ?? 0) + (query.data.queue.leased ?? 0)}</strong><small>{query.data.queue.done ?? 0} delivered</small></article></div>
      <section className="panel ops-card"><div className="section-head"><h2>Failed deliveries</h2></div><ErrorText error={error} />
        <Table headers={['Event', 'Created', 'Attempts', 'Failure', 'Action']} count={query.data.failed.length}>{query.data.failed.map(event =>
          <tr key={event.id}><td>{event.topic}</td><td>{date(event.created_at)}</td><td>{event.attempts}</td><td>{event.error}</td><td>
            <button className="text-link" disabled={busy} onClick={() => retry(event.id)}>Retry</button></td></tr>)}</Table>
      </section></>}</>
}
