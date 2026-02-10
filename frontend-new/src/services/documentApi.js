import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000'

// Create axios instance with default config
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Add auth token to all requests
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

/**
 * Get all document categories
 * @param {string} categoryType - Filter by category type (client_document, tax_document, general)
 */
export const getCategories = async (categoryType = 'client_document') => {
  const params = {}
  if (categoryType) {
    params.category_type = categoryType
  }
  const response = await apiClient.get('/api/document-categories', { params })
  return response.data
}

/**
 * Create a new document category
 * @param {object} data - Category data (name, description, sort_order, is_active)
 */
export const createCategory = async (data) => {
  const response = await apiClient.post('/api/document-categories', data)
  return response.data
}

/**
 * Update a document category
 * @param {number} categoryId - Category ID
 * @param {object} data - Category data (name, description, sort_order, is_active)
 */
export const updateCategory = async (categoryId, data) => {
  const response = await apiClient.put(`/api/document-categories/${categoryId}`, data)
  return response.data
}

/**
 * Delete a document category (only if no documents use it)
 * @param {number} categoryId - Category ID
 */
export const deleteCategory = async (categoryId) => {
  const response = await apiClient.delete(`/api/document-categories/${categoryId}`)
  return response.data
}

/**
 * Toggle a category's active status
 * @param {number} categoryId - Category ID
 */
export const toggleCategoryActive = async (categoryId) => {
  const response = await apiClient.post(`/api/document-categories/${categoryId}/toggle-active`)
  return response.data
}

/**
 * Batch update category sort orders
 * @param {Array} categories - Array of {id, sort_order} objects
 */
export const reorderCategories = async (categories) => {
  const response = await apiClient.post('/api/document-categories/reorder', { categories })
  return response.data
}

/**
 * Get all document categories including inactive ones
 */
export const getAllCategories = async () => {
  const response = await apiClient.get('/api/document-categories?active_only=false')
  return response.data
}

/**
 * Get all documents for a client
 * @param {string} customerCode - Client customer code
 * @param {object} params - Query parameters (category_id, policy_id, document_type)
 */
export const getClientDocuments = async (customerCode, params = {}) => {
  const response = await apiClient.get(`/api/clients/${customerCode}/documents`, { params })
  return response.data
}

/**
 * Upload a document for a client
 * @param {string} customerCode - Client customer code
 * @param {FormData} formData - Form data with file, category_id, policy_id, notes
 */
export const uploadDocument = async (customerCode, formData) => {
  const response = await apiClient.post(`/api/clients/${customerCode}/documents`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
  return response.data
}

/**
 * Get document metadata
 * @param {number} documentId - Document ID
 */
export const getDocument = async (documentId) => {
  const response = await apiClient.get(`/api/documents/${documentId}`)
  return response.data
}

/**
 * Download a document file
 * @param {number} documentId - Document ID
 * @returns {Blob} File blob
 */
export const downloadDocument = async (documentId) => {
  const response = await apiClient.get(`/api/documents/${documentId}/download`, {
    responseType: 'blob',
  })
  return response.data
}

/**
 * Update document metadata
 * @param {number} documentId - Document ID
 * @param {object} data - Update data (category_id, notes)
 */
export const updateDocument = async (documentId, data) => {
  const response = await apiClient.put(`/api/documents/${documentId}`, data)
  return response.data
}

/**
 * Delete a document
 * @param {number} documentId - Document ID
 */
export const deleteDocument = async (documentId) => {
  const response = await apiClient.delete(`/api/documents/${documentId}`)
  return response.data
}

/**
 * Reassign document to a different policy
 * @param {number} documentId - Document ID
 * @param {number|null} policyId - New policy ID (null for general)
 */
export const reassignDocument = async (documentId, policyId) => {
  const response = await apiClient.post(`/api/documents/${documentId}/reassign`, {
    policy_id: policyId,
  })
  return response.data
}

/**
 * Scan client directory for untracked documents
 * @param {string} customerCode - Client customer code
 */
export const scanClientDocuments = async (customerCode) => {
  const response = await apiClient.get(`/api/clients/${customerCode}/documents/scan`)
  return response.data
}

/**
 * Import manually saved documents into database
 * @param {string} customerCode - Client customer code
 * @param {object} data - Import data with array of files
 */
export const importClientDocuments = async (customerCode, data) => {
  const response = await apiClient.post(`/api/clients/${customerCode}/documents/import`, data)
  return response.data
}

export default {
  getCategories,
  createCategory,
  updateCategory,
  deleteCategory,
  toggleCategoryActive,
  reorderCategories,
  getAllCategories,
  getClientDocuments,
  uploadDocument,
  getDocument,
  downloadDocument,
  updateDocument,
  deleteDocument,
  reassignDocument,
  scanClientDocuments,
  importClientDocuments,
}
