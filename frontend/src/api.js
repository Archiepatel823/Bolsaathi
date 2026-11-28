const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
export const sessionId = (() => {
  let value = sessionStorage.getItem('bolsaathi-session')
  if (!value) { value = crypto.randomUUID(); sessionStorage.setItem('bolsaathi-session', value) }
  return value
})()

async function request(path, options = {}) {
  const res = await fetch(`${API}${path}`, options)
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body.detail || 'Something went wrong. Please try again.')
  return body
}
export const api = {
  products: (q = '', sort = 'relevance') => request(`/api/products?q=${encodeURIComponent(q)}&sort=${sort}`),
  cart: () => request(`/api/cart?session_id=${sessionId}`),
  add: (product_id, quantity = 1) => request(`/api/cart/items?session_id=${sessionId}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ product_id, quantity }) }),
  update: (productId, quantity) => request(`/api/cart/items/${productId}?session_id=${sessionId}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ quantity }) }),
  remove: productId => request(`/api/cart/items/${productId}?session_id=${sessionId}`, { method: 'DELETE' }),
  orders: () => request(`/api/orders?session_id=${sessionId}`),
  chat: message => request('/api/assistant/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message, session_id: sessionId }) }),
  transcribe: file => { const form = new FormData(); form.append('file', file, 'recording.wav'); form.append('session_id', sessionId); return request('/api/transcribe', { method: 'POST', body: form }) },
}
