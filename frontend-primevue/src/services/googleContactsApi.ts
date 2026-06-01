import { api } from '@/services/api'

export interface GoogleContactEmail {
  value: string
  type: string
}

export interface GoogleContactPhone {
  value: string
  type: string
}

export interface GoogleContact {
  id: number
  google_resource_name: string
  display_name: string | null
  given_name: string | null
  family_name: string | null
  organization: string | null
  photo_url: string | null
  emails: GoogleContactEmail[]
  phone_numbers: GoogleContactPhone[]
  google_address1: string | null
  google_city: string | null
  google_province: string | null
  google_postal_code: string | null
  synced_at: string | null
  match_status: 'pending' | 'approved' | 'rejected'
  match_score: number | null
  matched_client_id: string | null
  matched_client_name: string | null
  best_candidate_id: string | null
  best_candidate_name: string | null
}

export interface ContactMatchCandidate {
  customer_code: string
  name: string
  company_name: string | null
  email: string | null
  phone: string | null
  customer_type: string | null
  score: number
  reasons: string[]
}

export interface SyncResult {
  created: number
  updated: number
  total: number
}

export interface SyncUpdateAppData {
  first_name: string | null
  last_name: string | null
  company_name: string | null
  contact: string | null
  emails: { type: string; email: string }[]
  phones: { type: string; number: string }[]
  address1: string | null
  city: string | null
  province: string | null
  postal_code: string | null
}

export interface SyncUpdateGoogleData {
  given_name: string | null
  family_name: string | null
  organization: string | null
  emails: { value: string; type: string }[]
  phones: { value: string; type: string }[]
  address1: string | null
  city: string | null
  province: string | null
  postal_code: string | null
}

export interface SyncUpdatePayload {
  update_app: boolean
  update_google: boolean
  app: SyncUpdateAppData
  google: SyncUpdateGoogleData
}

export interface SyncUpdateResult {
  app_updated: boolean
  google_updated: boolean
  contact: GoogleContact
}

export const googleContactsApi = {
  sync() {
    return api.post<{ success: boolean; data: SyncResult }>('/google-contacts/sync')
  },

  list(params?: {
    status?: 'pending' | 'approved' | 'rejected' | 'all'
    search?: string
    page?: number
    per_page?: number
    sort?: 'name' | 'match_score'
    order?: 'asc' | 'desc'
  }) {
    return api.get<{
      success: boolean
      data: { contacts: GoogleContact[]; total: number; page: number; per_page: number }
    }>('/google-contacts/', { params })
  },

  getMatches(contactId: number) {
    return api.get<{ success: boolean; data: ContactMatchCandidate[] }>(
      `/google-contacts/${contactId}/matches`
    )
  },

  approve(contactId: number, customerCode: string) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/approve`,
      { customer_code: customerCode }
    )
  },

  reject(contactId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/reject`
    )
  },

  reset(contactId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/reset`
    )
  },

  remove(contactId: number) {
    return api.delete(`/google-contacts/${contactId}`)
  },

  syncUpdate(contactId: number, payload: SyncUpdatePayload) {
    return api.put<{ success: boolean; data: SyncUpdateResult }>(
      `/google-contacts/${contactId}/sync-update`,
      payload
    )
  },

  byClient(customerCode: string) {
    return api.get<{ success: boolean; data: (GoogleContact & { link_label: string | null })[] }>(
      `/google-contacts/by-client/${customerCode}`
    )
  },

  unlinkClient(contactId: number, customerCode: string) {
    return api.delete<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/clients/${customerCode}`
    )
  },
}
