export type Account = { id: string; name: string; email: string; role: 'admin' | 'customer' }
export type Product = {
  id: string; sku: string; slug: string; name: string; category: string; variant: string
  description: string; image: string; price: number; available: number; active: boolean
  low_threshold: number; stock?: number; reserved?: number
}
export type Catalog = { items: Product[]; total: number; page: number; limit: number; categories: string[] }
export type CartItem = {
  product_id: string; slug: string; name: string; image: string; price: number
  quantity: number; available: number; active: boolean
}
export type Cart = { items: CartItem[]; total: number }
export type Address = { name: string; street: string; city: string; region: string; postal: string; country: string }
export type SavedAddress = { id: string; details: Address }
export type Order = {
  id: string; number: string; status: string; total: number; created_at: string; expires_at: string; customer?: string
  account_id: string; address: Address
  items: { product_id: string; name: string; image: string; unit_price: number; quantity: number }[]
  history: { id: string; status: string; description: string; created_at: string }[]
  shipment: { tracking: string; status: string; estimated_at: string } | null
}
export type Payment = { id: string; order_id: string; label: string; status: string; amount: number; created_at: string }
export type Status = 'payment_pending' | 'paid' | 'processing' | 'shipped' | 'delivered' | 'failed' | 'cancelled'
export type AdminOverview = {
  revenue: number; orders: number; customers: number; failed_payments: number
  series: { date: string; value: number }[]; statuses: Partial<Record<Status, number>>
  recent: Order[]; inventory: { total: number; in_stock: number; low: number; out: number }
  low_products: Product[]; top_products: { name: string; units: number; revenue: number }[]
}
