import '@fontsource/dm-sans/latin-400.css'
import '@fontsource/dm-sans/latin-500.css'
import '@fontsource/dm-sans/latin-600.css'
import '@fontsource/dm-sans/latin-700.css'
import '@fontsource/manrope/latin-500.css'
import '@fontsource/manrope/latin-600.css'
import '@fontsource/manrope/latin-700.css'
import '@fontsource/manrope/latin-800.css'
import './styles.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes, useLocation } from 'react-router-dom'
import { AccountLayout, AuthPage, OrderPage, OrdersPage, ProfilePage, RequireAccount } from './account'
import { AdminLayout, OverviewPage, ProductsAdmin } from './admin'
import { CustomersAdmin, OrdersAdmin, PaymentsAdmin, SystemHealth } from './admin-operations'
import { CartPage, CheckoutPage } from './checkout'
import { Empty } from './components'
import { ShopProvider } from './state'
import { CatalogPage, Home, ProductPage, StoreLayout } from './store'

const client = new QueryClient({ defaultOptions: { queries: { staleTime: 20000, retry: false } } })

function Application() {
  const location = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [location.pathname])
  return <Routes>
    <Route element={<StoreLayout />}>
      <Route index element={<Home />} />
      <Route path="shop" element={<CatalogPage />} />
      <Route path="product/:slug" element={<ProductPage key={location.pathname} />} />
      <Route path="cart" element={<CartPage />} />
      <Route path="checkout" element={<CheckoutPage />} />
      <Route path="login" element={<AuthPage key="login" />} />
      <Route path="register" element={<AuthPage key="registration" register />} />
      <Route element={<RequireAccount />}>
        <Route path="account" element={<AccountLayout />}>
          <Route index element={<ProfilePage />} />
          <Route path="orders" element={<OrdersPage />} />
          <Route path="orders/:orderId" element={<OrderPage key={location.pathname} />} />
        </Route>
      </Route>
      <Route path="*" element={<div className="wrap page"><Empty title="Page not found"><Link className="button primary" to="/">Storefront</Link></Empty></div>} />
    </Route>
    <Route element={<RequireAccount admin />}>
      <Route path="admin" element={<AdminLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="orders" element={<OrdersAdmin />} />
        <Route path="products" element={<ProductsAdmin key="products" />} />
        <Route path="inventory" element={<ProductsAdmin key="inventory" inventory />} />
        <Route path="customers" element={<CustomersAdmin />} />
        <Route path="payments" element={<PaymentsAdmin />} />
        <Route path="analytics" element={<OverviewPage analytics />} />
        <Route path="health" element={<SystemHealth />} />
      </Route>
    </Route>
  </Routes>
}

createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter>
  <ShopProvider><Application /></ShopProvider>
</BrowserRouter></QueryClientProvider>)
