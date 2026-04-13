import { api } from '@/services/api'

export interface BudgetMonth {
  id: number
  budget_id: number
  month: number
  amount: number
  notes?: string
}

export interface Budget {
  id: number
  user_id: number
  category: string
  tax_category_id?: number | null
  tax_category_value?: string | null
  tax_category_label?: string | null
  year: number
  is_deductible: boolean
  description?: string
  monthly_amounts: BudgetMonth[]
  created_at: string
  updated_at: string
}

export interface TaxCategoryOption {
  value: number
  title: string
}

export interface TaxCategory {
  id: number
  value: string
  label: string
  category_group?: string
  is_active: boolean
  display_order: number
}

export interface CreateBudgetRequest {
  category: string
  description?: string
  initial_amount: number
  is_deductible: boolean
  tax_category_id: number | null
  year: number
}

export interface UpdateBudgetRequest {
  category?: string
  description?: string
  is_deductible?: boolean
  tax_category_id?: number | null
  year?: number
}

export interface UpdateMonthRequest {
  amount: number
  notes?: string
}

export interface CopyYearResponse {
  message: string
  copied_count: number
}

export const budgetApi = {
  getAll(params: Record<string, unknown> = {}) {
    return api.get<Budget[]>('/budgets', { params })
  },

  create(data: CreateBudgetRequest) {
    return api.post<Budget>('/budgets', data)
  },

  update(id: number, data: UpdateBudgetRequest) {
    return api.put<Budget>(`/budgets/${id}`, data)
  },

  delete(id: number) {
    return api.delete(`/budgets/${id}`)
  },

  updateMonth(budgetId: number, month: number, data: UpdateMonthRequest, rollover = false) {
    return api.put<Budget>(
      `/budgets/${budgetId}/monthly/${month}${rollover ? '?rollover=true' : ''}`,
      data,
    )
  },

  copyYear(fromYear: number, toYear: number) {
    return api.post<CopyYearResponse>('/budgets/copy-year', { from_year: fromYear, to_year: toYear })
  },

  getTaxCategories() {
    return api.get<TaxCategoryOption[]>('/tax-categories')
  },

  getDocuments(params: Record<string, unknown> = {}) {
    return api.get<{ data: TaxDocument[]; total?: number }>('/business/documents', { params })
  },

  getTaxSummary(taxYear: number) {
    return api.get<TaxSummary>('/business/tax-summary', { params: { tax_year: taxYear } })
  },

  uploadDocument(formData: FormData) {
    return api.post('/business/documents', formData)
  },

  deleteDocument(id: number) {
    return api.delete(`/documents/${id}`)
  },

  downloadDocument(id: number) {
    return api.get(`/documents/${id}/download`, { responseType: 'blob' })
  },

  getDocumentCategories(categoryType = 'tax_document') {
    return api.get<{ data: DocCategory[] }>('/document-categories', {
      params: { category_type: categoryType },
    })
  },
}

export interface TaxDocument {
  id: number
  filename: string
  document_category_id?: number
  tax_category_id?: number
  tax_category_label?: string
  expense_date?: string
  expense_amount?: number
  notes?: string
  created_at: string
}

export interface TaxSummaryCategory {
  tax_category: {
    id: number
    label: string
    value: string
  }
  total_amount: number
  receipt_count: number
}

export interface TaxSummary {
  grand_total: number
  total_receipts: number
  categories: TaxSummaryCategory[]
}

export interface DocCategory {
  id: number
  name: string
}

// ─── Tax Profile ──────────────────────────────────────────────────────────────

export interface TaxProfile {
  id?: number
  year?: number
  marital_status?: string
  spouse_income?: number
  number_of_children?: number
  children_under_7?: number
  vehicle_business_percent?: number
  home_office_business_percent?: number
  rrsp_contributions?: number
  childcare_expenses?: number
  medical_expenses?: number
  tuition_fees?: number
  other_income?: number
  tax_installments_paid?: number
  advertising?: number
  insurance?: number
  interest_bank_charges?: number
  professional_fees?: number
  office_expenses?: number
  supplies?: number
  meals_entertainment?: number
  rent?: number
  salaries_wages?: number
  telephone_utilities?: number
  travel?: number
  other_expenses?: number
  cca?: number
  vehicle_fuel?: number
  vehicle_license?: number
  vehicle_maintenance?: number
}

export interface BudgetProjectionItem {
  id: number
  category: string
  tax_category_value?: string | null
  monthly?: { month: number; amount: number | string }[]
  projected_annual_total?: number | null
}

export interface BudgetProjectionResponse {
  is_projection?: boolean
  budgets?: BudgetProjectionItem[]
}

export const taxProfileApi = {
  get(year: number) {
    return api.get<TaxProfile>('/tax-profiles', { params: { year } })
  },
  save(data: TaxProfile) {
    return api.post<TaxProfile>('/tax-profiles', data)
  },
  delete_(id: number) {
    return api.delete(`/tax-profiles/${id}`)
  },
}

export const budgetProjectionApi = {
  get(year: number) {
    return api.get<BudgetProjectionResponse>(`/budgets/projection/${year}`)
  },
}
