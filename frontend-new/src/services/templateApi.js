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
apiClient.interceptors.request.use(config => {
  const token = localStorage.getItem('auth_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }

  return config
})

/**
 * Get all document templates
 * @param {object} params - Query parameters (category, is_active, search, page, per_page)
 * @returns {Promise} Templates list with pagination
 */
export const getTemplates = async (params = {}) => {
  const response = await apiClient.get('/api/document-templates', { params })

  return response.data
}

/**
 * Upload a new template file
 * @param {File} file - The .docx template file
 * @param {object} metadata - Template metadata (name, description, category, requires_policy)
 * @returns {Promise} Created template with extracted variables
 */
export const uploadTemplate = async (file, metadata) => {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('name', metadata.name)
  if (metadata.description) formData.append('description', metadata.description)
  if (metadata.category) formData.append('category', metadata.category)
  if (metadata.requires_policy !== undefined) {
    formData.append('requires_policy', metadata.requires_policy)
  }
  if (metadata.show_coverages !== undefined) {
    formData.append('show_coverages', metadata.show_coverages)
  }
  if (metadata.show_certificate_holder !== undefined) {
    formData.append('show_certificate_holder', metadata.show_certificate_holder)
  }
  if (metadata.show_named_insured !== undefined) {
    formData.append('show_named_insured', metadata.show_named_insured)
  }

  const response = await apiClient.post('/api/document-templates/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })

  return response.data
}

/**
 * Get a specific template by ID
 * @param {number} templateId - Template ID
 * @returns {Promise} Template details with field mappings
 */
export const getTemplate = async templateId => {
  const response = await apiClient.get(`/api/document-templates/${templateId}`)

  return response.data
}

/**
 * Update template metadata
 * @param {number} templateId - Template ID
 * @param {object} data - Updated template data (name, description, category, is_active)
 * @returns {Promise} Updated template
 */
export const updateTemplate = async (templateId, data) => {
  const response = await apiClient.put(`/api/document-templates/${templateId}`, data)

  return response.data
}

/**
 * Delete a template (soft delete - sets is_active to false)
 * @param {number} templateId - Template ID
 * @returns {Promise} Success message
 */
export const deleteTemplate = async templateId => {
  const response = await apiClient.delete(`/api/document-templates/${templateId}`)

  return response.data
}

/**
 * Update template field mappings
 * @param {number} templateId - Template ID
 * @param {object} mappings - Field mappings (database_fields array, custom_fields array)
 * @returns {Promise} Updated template
 */
export const updateFieldMappings = async (templateId, mappings) => {
  const response = await apiClient.post(`/api/document-templates/${templateId}/field-mappings`, mappings)

  return response.data
}

/**
 * Get available database tables for field mapping
 * @returns {Promise} Array of table objects with name, label, description
 */
export const getAvailableTables = async () => {
  const response = await apiClient.get('/api/template-fields/available-tables')

  return response.data.tables
}

/**
 * Get fields for a specific table
 * @param {string} tableName - Table name (client, policy, commercial_coverage, etc.)
 * @returns {Promise} Array of field objects with name, type, description
 */
export const getTableFields = async tableName => {
  const response = await apiClient.get(`/api/template-fields/table/${tableName}/fields`)

  return response.data.fields
}

/**
 * Generate a document from a template
 * @param {number} templateId - Template ID
 * @param {object} params - Generation parameters (client_code, policy_id, custom_values)
 * @returns {Promise} Generated document with download URL
 */
export const generateDocument = async (templateId, params) => {
  const response = await apiClient.post(`/api/document-templates/${templateId}/generate`, params)

  return response.data
}

/**
 * Get generation history for a template
 * @param {number} templateId - Template ID
 * @param {object} params - Query parameters (page, per_page, success)
 * @returns {Promise} Generation logs with pagination
 */
export const getGenerationHistory = async (templateId, params = {}) => {
  const response = await apiClient.get(`/api/document-templates/${templateId}/generations`, { params })

  return response.data
}

/**
 * Get preview data for template generation
 * Used to build a sample context for testing field mappings
 * @param {string} clientCode - Client code
 * @param {number} policyId - Policy ID (optional)
 * @returns {Promise} Sample data object
 */
export const getPreviewData = async (clientCode, policyId = null) => {
  // This endpoint doesn't exist yet but would be useful for previewing
  // For now, we can fetch client and policy data separately
  const params = { client_code: clientCode }
  if (policyId) params.policy_id = policyId

  // TODO: Create a dedicated preview endpoint
  // For now, return a placeholder
  return {
    client: { customer_code: clientCode },
    policy: policyId ? { id: policyId } : null,
  }
}

export default {
  getTemplates,
  uploadTemplate,
  getTemplate,
  updateTemplate,
  deleteTemplate,
  updateFieldMappings,
  getAvailableTables,
  getTableFields,
  generateDocument,
  getGenerationHistory,
  getPreviewData,
}
