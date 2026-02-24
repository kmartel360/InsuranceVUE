import axios, { type AxiosInstance, type AxiosResponse, type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { API_BASE_URL } from '@/config/api'
import type {
  Client,
  Policy,
  TodoItem,
  LineOfBusiness,
  Budget,
  VehicleExpense,
  AutoCoverage,
} from '@/types'
import type {
  PaginatedResponse,
  PaginationParams,
  ClientSearchParams,
  PolicySearchParams,
  TodoSearchParams,
  CreateClientRequest,
  UpdateClientRequest,
  CreatePolicyRequest,
  UpdatePolicyRequest,
  CreateTodoRequest,
  UpdateTodoRequest,
  CreateBudgetRequest,
  UpdateBudgetRequest,
  CreateVehicleExpenseRequest,
  UpdateVehicleExpenseRequest,
} from '@/types/api'

// Axios instance with proper typing
const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api'
})

// Request interceptor for adding auth headers
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    // Add auth token
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    
    // Add X-Operator header for audit logging
    const operator = localStorage.getItem('operator') || 'system'
    config.headers['X-Operator'] = operator
    
    // Set Content-Type to application/json ONLY if not FormData
    if (!(config.data instanceof FormData)) {
      config.headers['Content-Type'] = 'application/json'
    }
    
    return config
  },
  (error: AxiosError) => Promise.reject(error)
)

interface VersionConflictError {
  type: 'VERSION_CONFLICT'
  message: string
  [key: string]: any
}

// Response interceptor for error handling
api.interceptors.response.use(
  (response: AxiosResponse) => response,
  (error: AxiosError): Promise<VersionConflictError | AxiosError> => {
    if (error.response?.status === 409) {
      // Version conflict - optimistic locking
      return Promise.reject({
        type: 'VERSION_CONFLICT' as const,
        message: 'This record was modified by another user. Please refresh and try again.',
        ...(error.response.data as Record<string, any>)
      } as VersionConflictError)
    }
    return Promise.reject(error)
  }
)

// Helper to build query string from filters
export const buildQueryString = (params: Record<string, any>): string => {
  const searchParams = new URLSearchParams()
  
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== '') {
      if (key.startsWith('filter[')) {
        // Filter parameters
        searchParams.append(key, String(value))
      } else if (Array.isArray(value)) {
        // Array parameters (e.g., include)
        value.forEach(v => searchParams.append(key, String(v)))
      } else {
        searchParams.append(key, String(value))
      }
    }
  })
  
  return searchParams.toString()
}

// Client API
export const clientApi = {
  getAll(params: ClientSearchParams = {}): Promise<AxiosResponse<PaginatedResponse<Client>>> {
    const query = buildQueryString(params)
    return api.get(`/clients${query ? '?' + query : ''}`)
  },
  
  getOne(customerCode: string, params: Record<string, any> = {}): Promise<AxiosResponse<Client>> {
    const query = buildQueryString(params)
    return api.get(`/clients/${customerCode}${query ? '?' + query : ''}`)
  },
  
  create(data: CreateClientRequest): Promise<AxiosResponse<Client>> {
    return api.post('/clients', data)
  },
  
  update(customerCode: string, data: UpdateClientRequest): Promise<AxiosResponse<Client>> {
    return api.put(`/clients/${customerCode}`, data)
  },
  
  delete(customerCode: string): Promise<AxiosResponse<void>> {
    return api.delete(`/clients/${customerCode}`)
  },
  
  getTodos(customerCode: string): Promise<AxiosResponse<TodoItem[]>> {
    return api.get(`/clients/${customerCode}/todos`)
  },
  
  merge(targetCode: string, sourceCode: string, dryRun: boolean = false): Promise<AxiosResponse<any>> {
    return api.post(`/clients/${targetCode}/merge/${sourceCode}${dryRun ? '?dry_run=true' : ''}`)
  },

  createPolicy(customerCode: string, policyData: CreatePolicyRequest): Promise<AxiosResponse<Policy>> {
    return api.post(`/clients/${customerCode}/policies`, policyData)
  },

  changeCustomerCode(oldCode: string, newCode: string): Promise<AxiosResponse<Client>> {
    return api.post(`/clients/${oldCode}/change-code`, { new_customer_code: newCode })
  }
}

// Policy API
export const policyApi = {
  getAll(params: PolicySearchParams = {}): Promise<AxiosResponse<PaginatedResponse<Policy>>> {
    const query = buildQueryString(params)
    return api.get(`/policies${query ? '?' + query : ''}`)
  },
  
  getOne(id: number | string): Promise<AxiosResponse<Policy>> {
    return api.get(`/policies/${id}`)
  },
  
  create(data: CreatePolicyRequest): Promise<AxiosResponse<Policy>> {
    return api.post('/policies', data)
  },
  
  update(id: number, data: UpdatePolicyRequest): Promise<AxiosResponse<Policy>> {
    return api.put(`/policies/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/policies/${id}`)
  },
  
  performAction(id: number, actionData: Record<string, any>): Promise<AxiosResponse<any>> {
    return api.post(`/policies/${id}/actions`, actionData)
  },

  issuePolicy(id: number): Promise<AxiosResponse<any>> {
    return api.post(`/policies/${id}/issue`)
  },

  deleteEvent(eventId: number): Promise<AxiosResponse<void>> {
    return api.delete(`/policy-events/${eventId}`)
  },

  updateEvent(eventId: number, eventData: Record<string, any>): Promise<AxiosResponse<any>> {
    return api.put(`/policy-events/${eventId}`, eventData)
  },

  getCoverage(policyId: number): Promise<AxiosResponse<any>> {
    return api.get(`/policies/${policyId}/commercial-coverage`)
  }
}

// Todo API
export const todoApi = {
  getAll(params: TodoSearchParams = {}): Promise<AxiosResponse<PaginatedResponse<TodoItem>>> {
    const query = buildQueryString(params)
    return api.get(`/todos${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<TodoItem>> {
    return api.get(`/todos/${id}`)
  },
  
  create(data: CreateTodoRequest): Promise<AxiosResponse<TodoItem>> {
    return api.post('/todos', data)
  },
  
  update(id: number, data: UpdateTodoRequest): Promise<AxiosResponse<TodoItem>> {
    return api.put(`/todos/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/todos/${id}`)
  }
}

// Line of Business API (formerly Policy Type)
export const lineOfBusinessApi = {
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<LineOfBusiness>>> {
    const query = buildQueryString(params)
    return api.get(`/line-of-business${query ? '?' + query : ''}`)
  },

  getOne(id: number): Promise<AxiosResponse<LineOfBusiness>> {
    return api.get(`/line-of-business/${id}`)
  },

  create(data: Partial<LineOfBusiness>): Promise<AxiosResponse<LineOfBusiness>> {
    return api.post('/line-of-business', data)
  },

  update(id: number, data: Partial<LineOfBusiness>): Promise<AxiosResponse<LineOfBusiness>> {
    return api.put(`/line-of-business/${id}`, data)
  },

  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/line-of-business/${id}`)
  }
}

// Policy Type API (Lines of Business) — legacy alias kept for backward compatibility
export const policyTypeApi = {
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<LineOfBusiness>>> {
    const query = buildQueryString(params)
    return api.get(`/policy-types${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<LineOfBusiness>> {
    return api.get(`/policy-types/${id}`)
  },
  
  create(data: Partial<LineOfBusiness>): Promise<AxiosResponse<LineOfBusiness>> {
    return api.post('/policy-types', data)
  },
  
  update(id: number, data: Partial<LineOfBusiness>): Promise<AxiosResponse<LineOfBusiness>> {
    return api.put(`/policy-types/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/policy-types/${id}`)
  }
}

interface InsuranceCompany {
  id: number
  name: string
  code?: string
  is_active: boolean
}

// Insurance Company API
export const insuranceCompanyApi = {
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<InsuranceCompany>>> {
    const query = buildQueryString(params)
    return api.get(`/insurance-companies${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<InsuranceCompany>> {
    return api.get(`/insurance-companies/${id}`)
  },
  
  create(data: Partial<InsuranceCompany>): Promise<AxiosResponse<InsuranceCompany>> {
    return api.post('/insurance-companies', data)
  },
  
  update(id: number, data: Partial<InsuranceCompany>): Promise<AxiosResponse<InsuranceCompany>> {
    return api.put(`/insurance-companies/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/insurance-companies/${id}`)
  }
}

interface CommercialCoverage {
  id: number
  policy_id: number
  [key: string]: any
}

// Commercial Coverage API
export const commercialCoverageApi = {
  getByPolicy(policyId: number | string): Promise<AxiosResponse<CommercialCoverage>> {
    return api.get(`/policies/${policyId}/commercial-coverage`)
  },
  
  createOrUpdate(policyId: number | string, data: Record<string, any>): Promise<AxiosResponse<CommercialCoverage>> {
    return api.post(`/policies/${policyId}/commercial-coverage`, data)
  },
  
  delete(policyId: number | string): Promise<AxiosResponse<void>> {
    return api.delete(`/policies/${policyId}/commercial-coverage`)
  },
  
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<CommercialCoverage>>> {
    const query = buildQueryString(params)
    return api.get(`/commercial-coverages${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<CommercialCoverage>> {
    return api.get(`/commercial-coverages/${id}`)
  }
}

// Auto Coverage API
export const autoCoverageApi = {
  getByPolicy(policyId: number): Promise<AxiosResponse<AutoCoverage>> {
    return api.get(`/policies/${policyId}/auto-coverage`)
  },
  
  createOrUpdate(policyId: number, data: Partial<AutoCoverage>): Promise<AxiosResponse<AutoCoverage>> {
    return api.post(`/policies/${policyId}/auto-coverage`, data)
  },
  
  delete(policyId: number): Promise<AxiosResponse<void>> {
    return api.delete(`/policies/${policyId}/auto-coverage`)
  },
  
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<AutoCoverage>>> {
    const query = buildQueryString(params)
    return api.get(`/auto-coverages${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<AutoCoverage>> {
    return api.get(`/auto-coverages/${id}`)
  },

  extractFromPDF(file: File): Promise<AxiosResponse<any>> {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/auto-coverage/extract-pdf', formData)
  }
}

interface Contact {
  id: number
  name: string
  email?: string
  phone?: string
  [key: string]: any
}

// Contact API
export const contactApi = {
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<Contact>>> {
    const query = buildQueryString(params)
    return api.get(`/contacts${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<Contact>> {
    return api.get(`/contacts/${id}`)
  },
  
  getByClientCode(_clientCode: string): Promise<AxiosResponse<Contact[]>> {
    // Contacts are global, not client-specific - just return all contacts
    return api.get('/contacts')
  },
  
  create(data: Partial<Contact>): Promise<AxiosResponse<Contact>> {
    return api.post('/contacts', data)
  },
  
  update(id: number, data: Partial<Contact>): Promise<AxiosResponse<Contact>> {
    return api.put(`/contacts/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/contacts/${id}`)
  }
}

interface Referral {
  id: number
  name: string
  source_type?: string
  [key: string]: any
}

// Referral API
export const referralApi = {
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<Referral>>> {
    const query = buildQueryString(params)
    return api.get(`/referrals${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<Referral>> {
    return api.get(`/referrals/${id}`)
  },
  
  create(data: Partial<Referral>): Promise<AxiosResponse<Referral>> {
    return api.post('/referrals', data)
  },
  
  update(id: number, data: Partial<Referral>): Promise<AxiosResponse<Referral>> {
    return api.put(`/referrals/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/referrals/${id}`)
  }
}

interface DocumentInfo {
  id: number
  filename: string
  [key: string]: any
}

// Certificate API - Use documentTemplateApi.generate() for document generation
export const certificateApi = {
  getClientDocuments(customerCode: string): Promise<AxiosResponse<DocumentInfo[]>> {
    return api.get(`/clients/${customerCode}/documents`)
  },
  
  downloadDocument(customerCode: string, docId: number): Promise<AxiosResponse<Blob>> {
    return api.get(`/clients/${customerCode}/documents/${docId}`, {
      responseType: 'blob'
    })
  },
  
  downloadPDF(customerCode: string, docId: number): Promise<AxiosResponse<Blob>> {
    return api.get(`/clients/${customerCode}/documents/${docId}/pdf`, {
      responseType: 'blob'
    })
  },
  
  deleteDocument(customerCode: string, docId: number): Promise<AxiosResponse<void>> {
    return api.delete(`/clients/${customerCode}/documents/${docId}`)
  },
  
  getContacts(): Promise<AxiosResponse<Contact[]>> {
    return api.get('/contacts')
  }
}

interface TaxCategoryResponse {
  title: string
  value: number
}

// Budget API
export const budgetApi = {
  getAll(params: Record<string, any> = {}): Promise<AxiosResponse<PaginatedResponse<Budget>>> {
    return api.get('/budgets', { params })
  },
  
  getById(id: number): Promise<AxiosResponse<Budget>> {
    return api.get(`/budgets/${id}`)
  },
  
  create(data: CreateBudgetRequest): Promise<AxiosResponse<Budget>> {
    return api.post('/budgets', data)
  },
  
  update(id: number, data: UpdateBudgetRequest): Promise<AxiosResponse<Budget>> {
    return api.put(`/budgets/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/budgets/${id}`)
  },
  
  copyYear(fromYear: number, toYear: number): Promise<AxiosResponse<any>> {
    return api.post('/budgets/copy-year', { from_year: fromYear, to_year: toYear })
  },
  
  getTaxCategories(): Promise<AxiosResponse<TaxCategoryResponse[]>> {
    return api.get('/tax-categories')
  }
}

// Vehicle Expense API
export const vehicleExpenseApi = {
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<VehicleExpense>>> {
    const query = buildQueryString(params)
    return api.get(`/vehicle-expenses${query ? '?' + query : ''}`)
  },
  
  getOne(id: number): Promise<AxiosResponse<VehicleExpense>> {
    return api.get(`/vehicle-expenses/${id}`)
  },
  
  create(data: CreateVehicleExpenseRequest): Promise<AxiosResponse<VehicleExpense>> {
    return api.post('/vehicle-expenses', data)
  },
  
  update(id: number, data: UpdateVehicleExpenseRequest): Promise<AxiosResponse<VehicleExpense>> {
    return api.put(`/vehicle-expenses/${id}`, data)
  },
  
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`/vehicle-expenses/${id}`)
  },
  
  calculateCCA(id: number, data: Record<string, any>): Promise<AxiosResponse<any>> {
    return api.post(`/vehicle-expenses/${id}/calculate-cca`, data)
  }
}

interface EmailTemplate {
  key: string
  name: string
  subject: string
  body: string
}

// Email Template API
export const emailTemplateApi = {
  getAll(params: PaginationParams = {}): Promise<AxiosResponse<PaginatedResponse<EmailTemplate>>> {
    const query = buildQueryString(params)
    return api.get(`/email-templates${query ? '?' + query : ''}`)
  },
  
  getByKey(key: string): Promise<AxiosResponse<EmailTemplate>> {
    return api.get(`/email-templates/${key}`)
  },
  
  create(data: Partial<EmailTemplate>): Promise<AxiosResponse<EmailTemplate>> {
    return api.post('/email-templates', data)
  },
  
  update(key: string, data: Partial<EmailTemplate>): Promise<AxiosResponse<EmailTemplate>> {
    return api.put(`/email-templates/${key}`, data)
  },
  
  delete(key: string): Promise<AxiosResponse<void>> {
    return api.delete(`/email-templates/${key}`)
  },
  
  reset(key: string): Promise<AxiosResponse<EmailTemplate>> {
    return api.post(`/email-templates/${key}/reset`)
  },
  
  getAvailableVariables(): Promise<AxiosResponse<Record<string, string[]>>> {
    return api.get('/email-templates/available-variables')
  },
  
  preview(key: string, data: Record<string, any> = {}): Promise<AxiosResponse<{ html: string; subject: string }>> {
    return api.post(`/email-templates/${key}/preview`, data)
  }
}

export default api
