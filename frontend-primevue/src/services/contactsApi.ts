import { api } from '@/services/api'

// ─── Types ───────────────────────────────────────────────────────────────────

export interface Contact {
  id: number
  name: string
  address1: string | null
  address2: string | null
  city: string | null
  province: string | null   // max 2 chars (e.g. "ON")
  postal_code: string | null
  created_at: string | null
}

export interface ContactsPage {
  data: Contact[]
  pagination: {
    page: number
    per_page: number
    total: number
    pages: number
  }
}

export type ContactPayload = Omit<Contact, 'id' | 'created_at'>

// ─── API ─────────────────────────────────────────────────────────────────────

export const contactsApi = {
  /**
   * Fetch a paginated list of contacts.
   * Optionally pass `search` to filter server-side (if supported),
   * or filter client-side after fetching with a large per_page.
   */
  async list(params: { page?: number; per_page?: number } = {}): Promise<ContactsPage> {
    const res = await api.get('/additional-interests', {
      params: { page: params.page ?? 1, per_page: params.per_page ?? 50 },
    })
    return res.data as ContactsPage
  },

  async get(id: number): Promise<Contact> {
    const res = await api.get(`/additional-interests/${id}`)
    return res.data as Contact
  },

  async create(payload: ContactPayload): Promise<Contact> {
    const res = await api.post('/additional-interests', payload)
    return res.data as Contact
  },

  async update(id: number, payload: Partial<ContactPayload>): Promise<Contact> {
    const res = await api.put(`/additional-interests/${id}`, payload)
    return res.data as Contact
  },

  async delete(id: number): Promise<void> {
    await api.delete(`/additional-interests/${id}`)
  },
}
