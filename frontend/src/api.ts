const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8001/api'
export type User = { id: number; email: string; full_name: string; role: 'ADMIN' | 'HOSPITAL'; hospital_id: number | null }
export type Hospital = { id: number; name: string; city: string; state: string; created_at?: string }
export type Medicine = { id: number; name: string; generic_name: string; category: string; strength: string; dosage_form: string; unit: string }
export type Batch = { id: number; hospital_id: number; medicine_id: number; batch_number: string; manufacturing_date: string; expiry_date: string; available_quantity: number; expiry_status: 'ACTIVE' | 'EXPIRING_SOON' | 'EXPIRED'; low_stock: boolean; medicine?: Medicine }
export type Transaction = { id: number; hospital_id: number; medicine_id: number; batch_id: number; transaction_type: 'STOCK_IN' | 'STOCK_OUT' | 'ADJUSTMENT'; quantity: number; notes?: string; created_at?: string }

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { ...options, headers: { 'Content-Type': 'application/json', ...(options.headers || {}) } })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || 'Something went wrong')
  return data
}

export const api = {
  register: (payload: unknown) => request<User>('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload: unknown) => request<{ access_token: string }>('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  me: (token: string) => request<User>('/auth/me', { headers: { Authorization: `Bearer ${token}` } }),
  hospitals: (token: string) => request<Hospital[]>('/hospitals', { headers: { Authorization: `Bearer ${token}` } }),
  createHospital: (token: string, payload: unknown) => request<Hospital>('/hospitals', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(payload) }),
  updateHospital: (token: string, id: number, payload: unknown) => request<Hospital>(`/hospitals/${id}`, { method: 'PUT', headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(payload) }),
  deleteHospital: (token: string, id: number) => request<void>(`/hospitals/${id}`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } }),
  medicines: (token: string, q = '') => request<Medicine[]>(`/medicines${q ? `?q=${encodeURIComponent(q)}` : ''}`, { headers: { Authorization: `Bearer ${token}` } }),
  createMedicine: (token: string, payload: unknown) => request<Medicine>('/medicines', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(payload) }),
  batches: (token: string, params = '') => request<{ items: Batch[]; total: number; pages: number }>(`/inventory/batches${params ? `?${params}` : ''}`, { headers: { Authorization: `Bearer ${token}` } }),
  createBatch: (token: string, payload: unknown) => request<Batch>('/inventory/batches', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(payload) }),
  transactions: (token: string, params = '') => request<{ items: Transaction[]; total: number; pages: number }>(`/inventory/transactions${params ? `?${params}` : ''}`, { headers: { Authorization: `Bearer ${token}` } }),
  moveStock: (token: string, payload: unknown) => request<Transaction[]>('/inventory/transactions', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(payload) }),
}

