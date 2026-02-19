import axios, { type AxiosInstance } from 'axios'
import { API_BASE_URL } from '@/config/api'

const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api/statements` : '/api/statements',
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use(
  config => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    const operator = localStorage.getItem('operator') || 'system'
    config.headers['X-Operator'] = operator
    return config
  },
  error => Promise.reject(error),
)

// ==================== TYPES ====================

export type StatementStatus = 'uploaded' | 'in_review' | 'reconciled' | 'discrepancy'
export type MatchStatus = 'unmatched' | 'auto' | 'manual'

export interface InsurerStatement {
  id: number
  insurance_company_id: number
  insurance_company_name?: string
  statement_month: string          // YYYY-MM
  statement_date: string           // YYYY-MM-DD
  reported_premium: number
  reported_commission: number
  status: StatementStatus
  file_name?: string
  notes?: string
  created_at: string
  uploaded_by?: string
  reconciled_at?: string
  reconciled_by?: string
  items?: StatementItem[]
}

export interface StatementItem {
  id: number
  statement_id: number
  raw_policy_number: string
  raw_transaction_type?: string
  raw_premium?: number
  raw_commission_rate?: number
  raw_commission?: number
  raw_insured_name?: string
  policy_id?: number
  policy_event_id?: number
  policy_number?: string          // resolved policy number
  insured_name?: string           // resolved insured name
  match_status: MatchStatus
  discrepancy_amount?: number
  ledger_entry_id?: number
  notes?: string
  created_at: string
}

export interface StatementSummaryStats {
  total_items: number
  matched_items: number
  unmatched_items: number
  raw_commission_total: number
  discrepancy_total: number
}

export interface StatementSummary extends InsurerStatement {
  stats: StatementSummaryStats
}

export interface StatementListParams {
  insurance_company_id?: number
  statement_month?: string
  status?: StatementStatus
  page?: number
  per_page?: number
}

export interface CreateStatementRequest {
  insurance_company_id: number
  statement_month: string
  statement_date: string
  reported_premium: number
  reported_commission: number
  file_name?: string
  notes?: string
}

export interface AddItemsRequest {
  items: Partial<StatementItem>[]
}

export interface ManualMatchRequest {
  policy_event_id: number
  notes?: string
}

// ==================== API METHODS ====================

const statementsApi = {
  // --- Statements CRUD ---

  list(params?: StatementListParams) {
    return api.get<{ success: boolean; statements: InsurerStatement[]; total: number; pages: number }>('/', { params })
  },

  get(id: number) {
    return api.get<{ success: boolean; statement: InsurerStatement }>(`/${id}`)
  },

  create(data: CreateStatementRequest) {
    return api.post<{ success: boolean; statement: InsurerStatement }>('/', data)
  },

  delete(id: number) {
    return api.delete<{ success: boolean }>(`/${id}`)
  },

  // --- Items ---

  addItems(statementId: number, items: Partial<StatementItem>[]) {
    return api.post<{ success: boolean; items: StatementItem[]; count: number }>(
      `/${statementId}/items`,
      items,
    )
  },

  updateItem(statementId: number, itemId: number, data: Partial<StatementItem>) {
    return api.patch<{ success: boolean; item: StatementItem }>(
      `/${statementId}/items/${itemId}`,
      data,
    )
  },

  deleteItem(statementId: number, itemId: number) {
    return api.delete<{ success: boolean }>(`/${statementId}/items/${itemId}`)
  },

  // --- Matching ---

  autoMatch(statementId: number) {
    return api.post<{ success: boolean; matched: number; unmatched: number; discrepancies: number }>(
      `/${statementId}/auto-match`,
    )
  },

  manualMatch(statementId: number, itemId: number, data: ManualMatchRequest) {
    return api.post<{ success: boolean; item: StatementItem }>(
      `/${statementId}/items/${itemId}/match`,
      data,
    )
  },

  unmatch(statementId: number, itemId: number) {
    return api.post<{ success: boolean; item: StatementItem }>(
      `/${statementId}/items/${itemId}/unmatch`,
    )
  },

  // --- Reconciliation ---

  reconcile(statementId: number, allowUnmatched = false) {
    return api.post<{
      success: boolean
      statement_id: number
      status: string
      ledger_entries_written: number
      discrepancy_total: number
      unmatched_remaining: number
    }>(
      `/${statementId}/reconcile`,
      { allow_unmatched: allowUnmatched },
    )
  },

  getSummary(statementId: number) {
    return api.get<{ success: boolean; summary: StatementSummary }>(`/${statementId}/summary`)
  },
}

export default statementsApi
