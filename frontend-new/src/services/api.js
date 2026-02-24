import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

const api = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api'
  // Don't set default Content-Type - let axios handle it based on data type
})

// Request interceptor for adding auth headers if needed
api.interceptors.request.use(
  config => {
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
  error => Promise.reject(error)
)

// Response interceptor for error handling
api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 409) {
      // Version conflict - optimistic locking
      return Promise.reject({
        type: 'VERSION_CONFLICT',
        message: 'This record was modified by another user. Please refresh and try again.',
        ...error.response.data
      })
    }
    return Promise.reject(error)
  }
)

// Helper to build query string from filters
export const buildQueryString = (params) => {
  const searchParams = new URLSearchParams()
  
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== '') {
      if (key.startsWith('filter[')) {
        // Filter parameters
        searchParams.append(key, value)
      } else if (Array.isArray(value)) {
        // Array parameters (e.g., include)
        value.forEach(v => searchParams.append(key, v))
      } else {
        searchParams.append(key, value)
      }
    }
  })
  
  return searchParams.toString()
}

// Client API
export const clientApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/clients${query ? '?' + query : ''}`)
  },
  
  getOne(customerCode, params = {}) {
    const query = buildQueryString(params)
    return api.get(`/clients/${customerCode}${query ? '?' + query : ''}`)
  },
  
  create(data) {
    return api.post('/clients', data)
  },
  
  update(customerCode, data) {
    return api.put(`/clients/${customerCode}`, data)
  },
  
  delete(customerCode) {
    return api.delete(`/clients/${customerCode}`)
  },
  
  getTodos(customerCode) {
    return api.get(`/clients/${customerCode}/todos`)
  },
  
  merge(targetCode, sourceCode, dryRun = false) {
    return api.post(`/clients/${targetCode}/merge/${sourceCode}${dryRun ? '?dry_run=true' : ''}`)
  },

  createPolicy(customerCode, policyData) {
    return api.post(`/clients/${customerCode}/policies`, policyData)
  },

  changeCustomerCode(oldCode, newCode) {
    return api.post(`/clients/${oldCode}/change-code`, { new_customer_code: newCode })
  }
}

// Policy API
export const policyApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/policies${query ? '?' + query : ''}`)
  },
  
  getOne(id) {
    return api.get(`/policies/${id}`)
  },
  
  create(data) {
    return api.post('/policies', data)
  },
  
  update(id, data) {
    return api.put(`/policies/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/policies/${id}`)
  },
  
  performAction(id, actionData) {
    return api.post(`/policies/${id}/actions`, actionData)
  },

  issuePolicy(id) {
    return api.post(`/policies/${id}/issue`)
  },

  deleteEvent(eventId) {
    return api.delete(`/policy-events/${eventId}`)
  },

  updateEvent(eventId, eventData) {
    return api.put(`/policy-events/${eventId}`, eventData)
  },

  getCoverage(policyId) {
    return api.get(`/policies/${policyId}/commercial-coverage`)
  }
}

// Todo API
export const todoApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/todos${query ? '?' + query : ''}`)
  },
  
  getOne(id) {
    return api.get(`/todos/${id}`)
  },
  
  create(data) {
    return api.post('/todos', data)
  },
  
  update(id, data) {
    return api.put(`/todos/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/todos/${id}`)
  }
}

// Policy Type API (Lines of Business)
export const policyTypeApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/policy-types${query ? '?' + query : ''}`)
  },
  
  getOne(id) {
    return api.get(`/policy-types/${id}`)
  },
  
  create(data) {
    return api.post('/policy-types', data)
  },
  
  update(id, data) {
    return api.put(`/policy-types/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/policy-types/${id}`)
  }
}

// Line of Business API
export const lineOfBusinessApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/line-of-business${query ? '?' + query : ''}`)
  },

  getOne(id) {
    return api.get(`/line-of-business/${id}`)
  },

  create(data) {
    return api.post('/line-of-business', data)
  },

  update(id, data) {
    return api.put(`/line-of-business/${id}`, data)
  },

  delete(id) {
    return api.delete(`/line-of-business/${id}`)
  }
}

// Insurance Company API
export const insuranceCompanyApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/insurance-companies${query ? '?' + query : ''}`)
      .then(response => {
        // Handle paginated response (returns { data, total, page, per_page })
        // Return full response for consumers to access pagination metadata
        return response
      })
  },
  
  getOne(id) {
    return api.get(`/insurance-companies/${id}`)
  },
  
  create(data) {
    return api.post('/insurance-companies', data)
  },
  
  update(id, data) {
    return api.put(`/insurance-companies/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/insurance-companies/${id}`)
  }
}

// Commercial Coverage API
export const commercialCoverageApi = {
  getByPolicy(policyId) {
    return api.get(`/policies/${policyId}/commercial-coverage`)
  },
  
  createOrUpdate(policyId, data) {
    return api.post(`/policies/${policyId}/commercial-coverage`, data)
  },
  
  delete(policyId) {
    return api.delete(`/policies/${policyId}/commercial-coverage`)
  },
  
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/commercial-coverages${query ? '?' + query : ''}`)
  },
  
  getOne(id) {
    return api.get(`/commercial-coverages/${id}`)
  }
}

// Auto Coverage API
export const autoCoverageApi = {
  getByPolicy(policyId) {
    return api.get(`/policies/${policyId}/auto-coverage`)
  },
  
  createOrUpdate(policyId, data) {
    return api.post(`/policies/${policyId}/auto-coverage`, data)
  },
  
  delete(policyId) {
    return api.delete(`/policies/${policyId}/auto-coverage`)
  },
  
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/auto-coverages${query ? '?' + query : ''}`)
  },
  
  getOne(id) {
    return api.get(`/auto-coverages/${id}`)
  }
}

// Contact API
export const contactApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/contacts${query ? '?' + query : ''}`)
  },
  
  getOne(id) {
    return api.get(`/contacts/${id}`)
  },
  
  getByClientCode(clientCode) {
    // Contacts are global, not client-specific - just return all contacts
    return api.get('/contacts')
  },
  
  create(data) {
    return api.post('/contacts', data)
  },
  
  update(id, data) {
    return api.put(`/contacts/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/contacts/${id}`)
  }
}

// Referral API
export const referralApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/referrals${query ? '?' + query : ''}`)
  },
  
  getOne(id) {
    return api.get(`/referrals/${id}`)
  },
  
  create(data) {
    return api.post('/referrals', data)
  },
  
  update(id, data) {
    return api.put(`/referrals/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/referrals/${id}`)
  }
}

// Certificate API - Use documentTemplateApi.generate() for document generation
export const certificateApi = {
  getClientDocuments(customerCode) {
    return api.get(`/clients/${customerCode}/documents`)
  },
  
  downloadDocument(customerCode, docId) {
    return api.get(`/clients/${customerCode}/documents/${docId}`, {
      responseType: 'blob'
    })
  },
  
  downloadPDF(customerCode, docId) {
    return api.get(`/clients/${customerCode}/documents/${docId}/pdf`, {
      responseType: 'blob'
    })
  },
  
  deleteDocument(customerCode, docId) {
    return api.delete(`/clients/${customerCode}/documents/${docId}`)
  },
  
  getContacts() {
    return api.get('/contacts')
  }
}

// Budget API
export const budgetApi = {
  getAll(params) {
    return api.get('/budgets', { params })
  },
  
  getById(id) {
    return api.get(`/budgets/${id}`)
  },
  
  create(data) {
    return api.post('/budgets', data)
  },
  
  update(id, data) {
    return api.put(`/budgets/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/budgets/${id}`)
  },
  
  copyYear(fromYear, toYear) {
    return api.post('/budgets/copy-year', { from_year: fromYear, to_year: toYear })
  },
  
  getTaxCategories() {
    return api.get('/tax-categories')
  }
}

// Vehicle Expense API
export const vehicleExpenseApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/vehicle-expenses${query ? '?' + query : ''}`)
      .then(response => {
        // Handle paginated response (returns { data, total, page, per_page })
        return response
      })
  },
  
  getOne(id) {
    return api.get(`/vehicle-expenses/${id}`)
  },
  
  create(data) {
    return api.post('/vehicle-expenses', data)
  },
  
  update(id, data) {
    return api.put(`/vehicle-expenses/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/vehicle-expenses/${id}`)
  },
  
  calculateCCA(id, data) {
    return api.post(`/vehicle-expenses/${id}/calculate-cca`, data)
  }
}

// Email Template API
export const emailTemplateApi = {
  getAll(params = {}) {
    const query = buildQueryString(params)
    return api.get(`/email-templates${query ? '?' + query : ''}`)
      .then(response => {
        // Handle paginated response (returns { data, total, page, per_page })
        return response
      })
  },
  
  getByKey(key) {
    return api.get(`/email-templates/${key}`)
  },
  
  create(data) {
    return api.post('/email-templates', data)
  },
  
  update(key, data) {
    return api.put(`/email-templates/${key}`, data)
  },
  
  delete(key) {
    return api.delete(`/email-templates/${key}`)
  },
  
  reset(key) {
    return api.post(`/email-templates/${key}/reset`)
  },
  
  getAvailableVariables() {
    return api.get('/email-templates/available-variables')
  },
  
  preview(key, data = {}) {
    return api.post(`/email-templates/${key}/preview`, data)
  }
}

export default api
