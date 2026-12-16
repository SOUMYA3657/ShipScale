import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, ArrowDownRight, ArrowLeft, ArrowRight, BarChart3, Box, CircleDollarSign, ClipboardList, Layers3, LayoutDashboard, LogOut, Plus, Search, ShoppingBag, Users } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { api, json } from './api'
import { Brand, ErrorText, ImageBox, Loading, Modal, Pager, StatusBadge } from './components'
import { date, money } from './format'
import { useShop } from './state'
import type { AdminOverview, Catalog, Product } from './types'

const nav = [
  { path: '', name: 'Overview', icon: LayoutDashboard }, { path: '/orders', name: 'Orders', icon: ClipboardList },
  { path: '/products', name: 'Products', icon: Box }, { path: '/inventory', name: 'Inventory', icon: Layers3 },
  { path: '/customers', name: 'Customers', icon: Users }, { path: '/payments', name: 'Payments', icon: CircleDollarSign },
  { path: '/analytics', name: 'Analytics', icon: BarChart3 }, { path: '/health', name: 'System health', icon: Activity },
]
export function AdminLayout() {
  const { account, signOut } = useShop()
  const [error, setError] = useState<unknown>()
  const navigate = useNavigate()
  return <div className="admin-shell"><aside className="sidebar">
    <Brand ops /><nav aria-label="Operations navigation">{nav.map(({ path, name, icon: Icon }) =>
      <NavLink end={!path} key={name} to={'/admin' + path}><Icon size={18} />{name}</NavLink>)}</nav>
    <div className="sidebar-bottom"><Link to="/"><ArrowLeft size={16} /> Storefront</Link>
      <button onClick={async () => { try { await signOut(); navigate('/') } catch (failure) { setError(failure) } }}><LogOut size={16} /> Sign out</button></div>
  </aside><div className="admin-main"><header className="admin-bar"><Link to="/admin">Operations workspace</Link>
    <div className="operator"><span>{account?.name.split(' ').map(word => word[0]).slice(0, 2).join('')}</span><div><strong>{account?.name}</strong><small>Administrator</small></div></div>
  </header><main className="admin-content"><ErrorText error={error} /><Outlet /></main></div></div>
}

function AdminHeading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return <div className="admin-heading"><div><h1>{title}</h1><p>{description}</p></div>{children}</div>
}
function Table({ headers, children, empty }: { headers: string[]; children: ReactNode; empty?: boolean }) {
  return <div className="table-scroll"><table><thead><tr>{headers.map(heading => <th key={heading} scope="col">{heading}</th>)}</tr></thead>
    <tbody>{empty ? <tr><td className="table-empty" colSpan={headers.length}>No matching records.</td></tr> : children}</tbody></table></div>
}
function RevenueChart({ points }: { points: AdminOverview['series'] }) {
  const high = Math.max(...points.map(point => point.value), 1)
  const low = Math.min(...points.map(point => point.value), 0)
  const range = high - low
  const baseline = high / range * 100
  return <div className="chart"><div className="chart-y"><span>{money(high)}</span><span>{money(Math.round((low + high) / 2))}</span><span>{money(low)}</span></div>
    <div className="chart-plot"><div className="chart-grid" /><div className="chart-baseline" style={{ top: baseline + '%' }} /><div className="bar-row">
      {points.map((point, index) => <div className="bar-slot" key={point.date}>
        <div className={point.value < 0 ? 'bar negative' : 'bar'} style={{
          top: (high - Math.max(0, point.value)) / range * 100 + '%',
          height: Math.abs(point.value) / range * 100 + '%',
        }}
          title={date(point.date) + ' · ' + money(point.value)} tabIndex={0} role="img" aria-label={date(point.date) + ' ' + money(point.value)} />
        <span>{(points.length <= 7 || index % Math.ceil(points.length / 6) === 0) ? point.date.slice(5).replace('-', '/') : ''}</span>
      </div>)}</div></div></div>
}

export function OverviewPage({ analytics = false }: { analytics?: boolean }) {
  const [days, setDays] = useState('7')
  const query = useQuery({ queryKey: ['admin', 'overview', days], queryFn: () => api<AdminOverview>('/admin/overview?days=' + days) })
  const data = query.data
  const cards = data ? [
    { name: 'Simulated revenue', value: money(data.revenue), icon: CircleDollarSign, tone: 'sun', caption: 'Net in selected period' },
    { name: 'Total orders', value: data.orders, icon: ShoppingBag, tone: 'blue', caption: 'All order statuses' },
    { name: 'Customers', value: data.customers, icon: Users, tone: 'green', caption: 'Registered accounts' },
    { name: 'Failed payments', value: data.failed_payments, icon: ArrowDownRight, tone: 'rose', caption: 'Simulated declines' },
  ] : []
  return <><AdminHeading title={analytics ? 'Sales analytics' : 'Overview'} description={analytics ? 'Review simulated sales and your best-selling products.' : 'Monitor sales, fulfillment, and stock from one workspace.'}>
    <label className="period-select"><span className="sr-only">Revenue period</span><select value={days} onChange={event => setDays(event.target.value)}>
      {[7, 14, 30].map(value => <option key={value} value={value}>Last {value} days</option>)}</select></label></AdminHeading>
    {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
    {data && <><div className="metric-grid">{cards.map(card => <section className="panel metric" key={card.name}><span className={'metric-icon ' + card.tone}><card.icon size={20} /></span>
      <p>{card.name}</p><strong>{card.value}</strong><small>{card.caption}</small></section>)}</div>
      <div className="ops-grid"><section className="panel ops-card"><div className="section-head"><div><h2>Revenue over time</h2><p>Simulated payments, after refunds</p></div><span className="legend-dot">Net revenue</span></div>
        <RevenueChart points={data.series} /></section>
        <section className="panel ops-card"><div className="section-head"><div><h2>Inventory status</h2><p>{data.inventory.total} active products</p></div><Layers3 size={19} /></div>
          {([{ name: 'In stock', value: data.inventory.in_stock, tone: 'healthy' }, { name: 'Low stock', value: data.inventory.low, tone: 'pending' },
            { name: 'Out of stock', value: data.inventory.out, tone: 'failed' }]).map(item =>
            <div className="inventory-stat" key={item.name}><span><i className={item.tone} />{item.name}</span><strong>{item.value}</strong></div>)}
          <Link to="/admin/inventory" className="text-link">Manage inventory <ArrowRight size={16} /></Link>
        </section></div>
      <div className="ops-grid"><section className="panel ops-card"><div className="section-head"><h2>{analytics ? 'Best-selling products' : 'Recent orders'}</h2>
        {!analytics && <Link to="/admin/orders" className="text-link">View all <ArrowRight size={15} /></Link>}</div>
        {analytics ? <Table headers={['Product', 'Units sold', 'Revenue']} empty={!data.top_products.length}>{data.top_products.map(product =>
          <tr key={product.name}><td>{product.name}</td><td>{product.units}</td><td>{money(product.revenue)}</td></tr>)}</Table>
          : <Table headers={['Order', 'Customer', 'Status', 'Total']} empty={!data.recent.length}>{data.recent.map(order =>
            <tr key={order.id}><td><Link to={'/admin/orders?focus=' + order.id}>{order.number}</Link></td><td>{order.customer}</td><td><StatusBadge value={order.status}/></td><td>{money(order.total)}</td></tr>)}</Table>}
      </section><section className="panel ops-card"><div className="section-head"><h2>{analytics ? 'Order status' : 'Stock alerts'}</h2></div>
        {analytics ? Object.entries(data.statuses).map(([name, value]) => <div key={name} className="inventory-stat"><StatusBadge value={name} /><strong>{value}</strong></div>)
          : data.low_products.length ? data.low_products.map(product => <div className="inventory-stat" key={product.id}><span>{product.name}</span><strong>{product.available} left</strong></div>)
          : <p>Stock levels are within expected ranges.</p>}
      </section></div></>}
  </>
}

function useAction() {
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  async function act(run: () => Promise<unknown>) {
    setError(undefined); setBusy(true)
    try { await run() } catch (failure) { setError(failure) } finally { setBusy(false) }
  }
  return { error, setError, busy, act }
}

type Edit = { mode: 'product'; value?: Product } | { mode: 'stock' | 'archive' | 'history'; value: Product }
type Movement = { id: string; stock_delta: number; reserved_delta: number; reason: string; created_at: string }
function History({ product }: { product: Product }) {
  const query = useQuery({ queryKey: ['admin', 'stock', product.id], queryFn: () => api<Movement[]>('/admin/products/' + product.id + '/movements') })
  if (query.isPending) return <Loading />
  if (query.error) return <ErrorText error={query.error} />
  return <Table headers={['Date', 'Reason', 'Stock Δ', 'Reserved Δ']} empty={!query.data?.length}>{query.data?.map(entry =>
    <tr key={entry.id}><td>{date(entry.created_at)}</td><td>{entry.reason}</td><td>{entry.stock_delta}</td><td>{entry.reserved_delta}</td></tr>)}</Table>
}
export function ProductsAdmin({ inventory = false }: { inventory?: boolean }) {
  const [page, setPage] = useState(1)
  const [term, setTerm] = useState('')
  const [edit, setEdit] = useState<Edit | null>(null)
  const client = useQueryClient()
  const action = useAction()
  const query = useQuery({ queryKey: ['admin', 'products', page, term], queryFn: () => api<Catalog>('/admin/products?' + new URLSearchParams({ page: String(page), q: term })) })
  const title = edit?.mode === 'product' ? edit.value ? 'Edit product' : 'Add product'
    : edit?.mode === 'stock' ? 'Adjust stock' : edit?.mode === 'archive' ? (edit.value.active ? 'Archive product?' : 'Restore product?') : 'Inventory history'
  function open(value: Edit) { action.setError(undefined); setEdit(value) }
  async function refresh() {
    setEdit(null)
    await Promise.all([client.invalidateQueries({ queryKey: ['admin'] }), client.invalidateQueries({ queryKey: ['catalog'] }),
      client.invalidateQueries({ queryKey: ['product'] })])
  }
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!edit) return
    const form = new FormData(event.currentTarget)
    void action.act(async () => {
      if (edit.mode === 'product') {
        await api('/admin/products' + (edit.value ? '/' + edit.value.id : ''), json(edit.value ? 'PUT' : 'POST', {
          sku: form.get('sku'), name: form.get('name'), category: form.get('category'), variant: form.get('variant'),
          description: form.get('description'), image: form.get('image'), price: Math.round(Number(form.get('price')) * 100),
          low_threshold: Number(form.get('low_threshold')),
        }))
      } else if (edit.mode === 'stock') {
        await api('/admin/products/' + edit.value.id + '/stock', json('POST', { delta: Number(form.get('delta')), reason: form.get('reason') }))
      }
      await refresh()
    })
  }
  return <><AdminHeading title={inventory ? 'Inventory' : 'Products'} description={inventory ? 'Track available, reserved, and physical stock by SKU.' : 'Manage the items available in the ShipScale catalog.'}>
    {!inventory && <button className="button primary" onClick={() => open({ mode: 'product' })}><Plus size={17} /> Add product</button>}</AdminHeading>
    <section className="panel ops-card"><form className="table-tools" onSubmit={event => { event.preventDefault(); setPage(1); setTerm(String(new FormData(event.currentTarget).get('q') ?? '')) }}>
      <div className="search-field"><Search size={17} /><input name="q" placeholder="Name or SKU" aria-label="Find products" maxLength={100} /><button>Search</button></div></form>
    {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
    {query.data && <><Table empty={!query.data.items.length} headers={inventory ? ['Product', 'SKU', 'On hand', 'Reserved', 'Available', 'Status', 'Actions']
      : ['Product', 'SKU', 'Category', 'Price', 'Visibility', 'Actions']}>{query.data.items.map(product =>
      <tr key={product.id}><td><div className="table-product"><ImageBox image={product.image} name={product.name} /><strong>{product.name}</strong></div></td><td>{product.sku}</td>
        {inventory ? <><td>{product.stock}</td><td>{product.reserved}</td><td>{product.available}</td>
          <td><StatusBadge value={!product.available ? 'out_of_stock' : product.available <= product.low_threshold ? 'low_stock' : 'in_stock'} /></td>
          <td className="row-actions"><button className="text-link" onClick={() => open({ mode: 'stock', value: product })}>Adjust</button>
            <button className="text-link" onClick={() => open({ mode: 'history', value: product })}>History</button></td></>
          : <><td>{product.category}</td><td>{money(product.price)}</td><td><StatusBadge value={product.active ? 'active' : 'archived'} /></td>
          <td className="row-actions"><button className="text-link" onClick={() => open({ mode: 'product', value: product })}>Edit</button>
            <button className="text-link" onClick={() => open({ mode: 'archive', value: product })}>{product.active ? 'Archive' : 'Restore'}</button></td></>}
      </tr>)}</Table><Pager page={page} more={page * query.data.limit < query.data.total} move={setPage} /></>}
    </section>
    {edit && <Modal title={title} close={() => setEdit(null)}>
      {edit.mode === 'product' && <form className="admin-form" onSubmit={save}>
        <label>Product name<input name="name" defaultValue={edit.value?.name} required minLength={2} maxLength={120} /></label>
        <label>SKU<input name="sku" defaultValue={edit.value?.sku} required minLength={2} maxLength={32} /></label>
        <label>Category<input name="category" defaultValue={edit.value?.category} required minLength={2} maxLength={48} /></label>
        <label>Variant<input name="variant" defaultValue={edit.value?.variant} maxLength={80} /></label>
        <label>USD price<input name="price" type="number" min="0.01" step="0.01" defaultValue={edit.value ? edit.value.price / 100 : ''} required /></label>
        <label>Low-stock threshold<input name="low_threshold" type="number" min={0} max={10000} defaultValue={edit.value?.low_threshold ?? 5} required /></label>
        <label className="wide">Product image URL<input name="image" defaultValue={edit.value?.image} placeholder="/images/backpack.webp" maxLength={500} /></label>
        <label className="wide">Description<textarea name="description" defaultValue={edit.value?.description} required minLength={3} maxLength={2000} /></label>
        <div className="wide"><ErrorText error={action.error} /><button className="button primary" disabled={action.busy}>Save product</button></div></form>}
      {edit.mode === 'stock' && <form onSubmit={save}><p>{edit.value.name} · {edit.value.available} available</p>
        <label>Units to add or remove<input name="delta" type="number" required min={-100000} max={100000} placeholder="Example 10 or -4" /></label>
        <label>Reason<input name="reason" required minLength={3} maxLength={140} /></label><ErrorText error={action.error} />
        <button className="button primary" disabled={action.busy}>Save adjustment</button></form>}
      {edit.mode === 'history' && <History product={edit.value} />}
      {edit.mode === 'archive' && <><p>{edit.value.name} {edit.value.active ? 'will be hidden from the storefront.' : 'will return to the storefront.'}</p><ErrorText error={action.error} />
        <button className="button primary" disabled={action.busy} onClick={() => action.act(async () => {
          await api('/admin/products/' + edit.value.id + (edit.value.active ? '' : '/restore'), json(edit.value.active ? 'DELETE' : 'POST'))
          await refresh()
        })}>{edit.value.active ? 'Archive product' : 'Restore product'}</button></>}
    </Modal>}
  </>
}
