import { useQuery } from '@tanstack/react-query'
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, Box, ChevronRight, Headphones, Menu, PackageCheck, Plus, Search, ShoppingBag, SlidersHorizontal, Truck, UserRound, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from './api'
import { Brand, Empty, ErrorText, ImageBox, Loading, Pager } from './components'
import { money } from './format'
import { toCartItem, useShop } from './state'
import type { Catalog, Product } from './types'

export function StoreLayout() {
  const { account, cart } = useShop()
  const navigate = useNavigate()
  const location = useLocation()
  const [search, setSearch] = useState(false)
  const [menu, setMenu] = useState(false)
  const [term, setTerm] = useState('')
  const count = cart.items.reduce((sum, item) => sum + item.quantity, 0)
  function runSearch(event: FormEvent) {
    event.preventDefault()
    setSearch(false)
    navigate('/shop?' + new URLSearchParams({ q: term.trim() }))
  }
  return <>
    <a className="skip-link" href="#content">Skip to content</a>
    <div className="announcement"><div className="wrap announcement-inner"><span><Truck size={14} /> Complimentary standard shipping on all orders</span>
      <Link to="/account/orders">Track an order <ArrowUpRight size={13} /></Link></div></div>
    <header className="store-header"><div className="wrap header-inner">
      <Brand />
      <nav className={menu ? 'store-nav expanded' : 'store-nav'} aria-label="Main navigation" onClick={() => setMenu(false)}>
        <NavLink to="/shop" end>Shop all</NavLink><NavLink to="/shop?category=Carry" className={() => location.search.includes('category=Carry') ? 'active' : ''}>Carry</NavLink>
        <NavLink to="/shop?category=Tech" className={() => location.search.includes('category=Tech') ? 'active' : ''}>Tech</NavLink>
        <NavLink to="/shop?category=Drinkware" className={() => location.search.includes('category=Drinkware') ? 'active' : ''}>Drinkware</NavLink>
      </nav>
      <div className="header-actions">
        <button className="icon-button" aria-label={search ? 'Close search' : 'Open search'} aria-expanded={search} onClick={() => setSearch(!search)}>{search ? <X size={20} /> : <Search size={20} />}</button>
        <Link className="icon-button account-link" to={account ? '/account' : '/login'} aria-label="Account"><UserRound size={20} /></Link>
        <Link className="bag-link" to="/cart" aria-label={'Shopping bag, ' + count + ' items'}><ShoppingBag size={19} /><span>{count}</span></Link>
        <button className="icon-button menu-trigger" aria-label="Toggle menu" aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X size={22} /> : <Menu size={22} />}</button>
      </div>
    </div>{search && <form className="wrap header-search" onSubmit={runSearch}><label htmlFor="search">Search the collection</label>
      <div><input id="search" autoFocus value={term} onChange={event => setTerm(event.target.value)} placeholder="Try backpack or headphones" />
        <button className="button primary">Search <Search size={16} /></button></div></form>}</header>
    <main id="content"><Outlet /></main>
    <footer className="store-footer"><div className="wrap footer-inner"><div><Brand /><p>Thoughtfully selected gear for everyday use.</p></div>
      <nav aria-label="Footer navigation"><Link to="/shop">Shop all</Link><Link to="/account/orders">Track an order</Link>
        <Link to="/admin">Operations <ArrowUpRight size={14} /></Link></nav></div>
      <div className="wrap footer-base"><span>© {new Date().getFullYear()} ShipScale</span><span>Demo store · Simulated payments and shipments</span></div></footer>
  </>
}

export function Home() {
  const featured = useQuery({ queryKey: ['catalog', 'home'], queryFn: () => api<Catalog>('/products?limit=3') })
  return <>
    <section className="wrap home-hero" aria-labelledby="hero-title">
      <div className="hero-visual"><div className="hero-copy">
        <p className="overline hero-kicker"><span /> THE EVERYDAY COLLECTION</p>
        <h1 id="hero-title">Everyday gear.<br/><em>Better considered.</em></h1>
        <p>Carry, tech, and drinkware selected for the way you move through the day.</p>
        <Link className="button hero-button" to="/shop">Shop the collection <ArrowUpRight size={18} /></Link>
      </div>
      <Link className="hero-product" to="/product/transit-pack-ss-001"><span>Transit Pack</span><ArrowUpRight size={14} /></Link>
      </div>
    </section>
    <section className="wrap benefits" aria-label="Shopping information">
      <div><Truck /><span><strong>Free standard shipping</strong><small>On every order</small></span></div>
      <Link to="/account/orders"><PackageCheck /><span><strong>Track your delivery</strong><small>From purchase to doorstep</small></span></Link>
      <Link to="/shop"><Box /><span><strong>Made for daily use</strong><small>Explore the collection</small></span></Link>
    </section>
    <section className="wrap featured" aria-labelledby="featured-title">
      <div className="section-head"><div><p className="overline section-kicker">THE COLLECTION</p><h2 id="featured-title">Featured essentials</h2></div>
        <Link className="text-link" to="/shop">View all products <ArrowRight size={17} /></Link></div>
      {featured.isPending && <Loading />}{featured.error && <ErrorText error={featured.error} />}
      {featured.data && (featured.data.items.length ? <div className="product-grid">{featured.data.items.map(product => <ProductCard key={product.id} product={product} />)}</div>
        : <Empty title="The collection is empty" />)}
    </section>
    <section className="wrap shop-categories"><div className="section-head"><h2>Shop by category</h2></div>
      <div className="category-grid">{[{ name: 'Carry', icon: ShoppingBag }, { name: 'Tech', icon: Headphones }, { name: 'Drinkware', icon: Box }].map(item =>
        <Link to={'/shop?category=' + item.name} key={item.name}><item.icon size={23} /><strong>{item.name}</strong><ArrowUpRight size={17} /></Link>)}</div>
    </section>
  </>
}

function AddButton({ product, quantity = 1, compact = false }: { product: Product; quantity?: number; compact?: boolean }) {
  const { cart, change } = useShop()
  const [busy, setBusy] = useState(false)
  const [added, setAdded] = useState(false)
  const [error, setError] = useState<unknown>()
  const used = cart.items.find(item => item.product_id === product.id)?.quantity ?? 0
  async function add() {
    setBusy(true); setError(undefined); setAdded(false)
    try {
      await change(toCartItem(product), used + quantity)
      setAdded(true)
    } catch (failure) { setError(failure) }
    finally { setBusy(false) }
  }
  return <div className={compact ? 'card-add' : 'product-add'}>
    <button className={compact ? 'icon-button quick-add' : 'button primary full'} disabled={busy || used + quantity > product.available || used + quantity > 99}
      type="button" onClick={add} aria-label={compact ? 'Add ' + product.name + ' to bag' : undefined}>
      {compact ? <Plus size={19} /> : <ShoppingBag size={18} />}{!compact && (busy ? 'Adding…' : product.available ? 'Add to bag' : 'Sold out')}
    </button>
    {added && <span className="add-note" role="status">Added to bag</span>}{error != null && <ErrorText error={error} />}
  </div>
}
function ProductCard({ product }: { product: Product }) {
  return <article className="product-card">
    <div className="product-card-visual"><Link to={'/product/' + product.slug} aria-label={'View ' + product.name}><ImageBox image={product.image} name={product.name} /></Link>
      {!product.available && <span className="stock-note">Sold out</span>}<AddButton product={product} compact /></div>
    <div className="product-card-info"><span className="product-category">{product.category}</span>
      <div><Link to={'/product/' + product.slug}><h3>{product.name}</h3></Link><strong>{money(product.price)}</strong></div>
      {product.variant && <p>{product.variant}</p>}</div>
  </article>
}
export function CatalogPage() {
  const [params, setParams] = useSearchParams()
  const [filters, showFilters] = useState(false)
  const page = Math.max(1, Number(params.get('page')) || 1)
  const q = params.get('q') ?? ''
  const category = params.get('category') ?? ''
  const stocked = params.get('stocked') === 'true'
  const sort = params.get('sort') || 'featured'
  const min = params.get('min_price') ?? ''
  const max = params.get('max_price') ?? ''
  const query = useQuery({ queryKey: ['catalog', params.toString()], queryFn: () => api<Catalog>('/products?' + params) })
  function modify(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (key !== 'page') next.delete('page')
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next)
  }
  function prices(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const next = new URLSearchParams(params); next.delete('page')
    for (const name of ['min_price', 'max_price']) {
      const value = String(data.get(name) ?? '')
      if (value) next.set(name, String(Math.round(Number(value) * 100)))
      else next.delete(name)
    }
    setParams(next)
  }
  return <div className="wrap page catalog-page">
    <div className="crumb"><Link to="/">Home</Link><ChevronRight size={14} /> Shop</div>
    <div className="page-heading"><p className="overline section-kicker">THE EVERYDAY COLLECTION</p><h1>{category || 'Shop all'}</h1>
      <p>Explore our everyday carry, tech, and drinkware.</p></div>
    <div className="catalog-toolbar"><div className="category-pills">
      {['', ...(query.data?.categories ?? ['Carry', 'Drinkware', 'Tech'])].map(item =>
        <button key={item} aria-pressed={category === item} className={category === item ? 'selected' : ''} onClick={() => modify('category', item)}>{item || 'All products'}</button>)}</div>
      <button className="button outline" onClick={() => showFilters(!filters)} aria-expanded={filters}><SlidersHorizontal size={17} /> Filters <ArrowDown size={14} /></button></div>
    <form className="catalog-controls" role="search" key={q} onSubmit={event => {
      event.preventDefault(); modify('q', String(new FormData(event.currentTarget).get('q') ?? '').trim())
    }}><div className="search-field"><Search size={17} /><input name="q" aria-label="Search products" placeholder="Search products" defaultValue={q} maxLength={100} />
      <button type="submit">Search</button></div>
      <label className="sort-field">Sort by <select value={sort} onChange={event => modify('sort', event.target.value)}>
        <option value="featured">Featured</option><option value="new">Newest</option><option value="price-asc">Price, low to high</option>
        <option value="price-desc">Price, high to low</option><option value="name">Name</option></select></label>
    </form>
    {filters && <form className="filter-panel" onSubmit={prices} key={min + ':' + max}>
      <label>Minimum price <input name="min_price" type="number" min="0" step="0.01" defaultValue={min ? Number(min) / 100 : ''} placeholder="$0" /></label>
      <label>Maximum price <input name="max_price" type="number" min="0" step="0.01" defaultValue={max ? Number(max) / 100 : ''} placeholder="Any" /></label>
      <label className="check"><input type="checkbox" checked={stocked} onChange={event => modify('stocked', event.target.checked ? 'true' : '')} /> In stock only</label>
      <button className="button primary">Apply prices</button><button type="button" className="button outline" onClick={() => setParams({})}>Clear all</button>
    </form>}
    {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
    {query.data && <><p className="results">{query.data.total} {query.data.total === 1 ? 'product' : 'products'} {q && 'matching “' + q + '”'}</p>
      {query.data.items.length ? <div className="product-grid">{query.data.items.map(product => <ProductCard key={product.id} product={product} />)}</div>
        : <Empty title="No products match these filters"><button className="button outline" onClick={() => setParams({})}>Clear filters</button></Empty>}
      <Pager page={page} more={page * query.data.limit < query.data.total} move={next => modify('page', String(next))} /></>}
  </div>
}
export function ProductPage() {
  const { slug } = useParams()
  const query = useQuery({ queryKey: ['product', slug], queryFn: () => api<Product>('/products/' + slug) })
  const [quantity, setQuantity] = useState(1)
  const product = query.data
  return <div className="wrap page product-page"><Link className="text-link back-link" to="/shop"><ArrowLeft size={17} /> Back to shop</Link>
    {query.isPending && <Loading />}{query.error && <ErrorText error={query.error} />}
    {product && <div className="detail-grid"><ImageBox image={product.image} name={product.name} />
      <div className="detail-copy"><p className="overline section-kicker">{product.category}</p><h1>{product.name}</h1>
        <p className="detail-price">{money(product.price)}</p><p>{product.description}</p>
        {product.variant && <p className="variant">Style <strong>{product.variant}</strong></p>}
        <p className="avail"><i />{product.available ? product.available + ' available' : 'Sold out'}</p>
        <label className="quantity-label">Quantity <input type="number" min={1} max={Math.min(product.available, 99)} value={quantity} disabled={!product.available} onChange={event =>
          setQuantity(Math.min(Math.max(Number(event.target.value) || 1, 1), Math.max(1, Math.min(product.available, 99))))} /></label>
        <AddButton product={product} quantity={quantity} /><Link to="/cart" className="text-link">View shopping bag <ArrowRight size={16} /></Link>
      </div></div>}
  </div>
}
