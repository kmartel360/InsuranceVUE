import axios, { type AxiosInstance } from 'axios'
import type { PaginationParams, PaginatedResponse } from '@/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000'

// Create axios instance with default config
const apiClient: AxiosInstance = axios.create({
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

interface DocumentTemplate {
  id: number
  name: string
  description?: string
  category?: string
  file_path: string
  requires_policy: boolean
  show_coverages?: boolean
  show_certificate_holder?: boolean
  show_named_insured?: boolean
  is_active: boolean
  created_at: string
  updated_at: string
  field_mappings?: FieldMapping[]
  detected_variables?: string[]
}

export type { DocumentTemplate }

interface FieldMapping {
  placeholder: string
  database_field?: string
  table?: string
  custom_value?: string
  description?: string
}

// Field mappings for update/create operations
export interface DatabaseFieldMapping {
  variable_name: string
  source_table: string
  source_field: string
}

export interface CustomFieldMapping {
  name: string
  field_type: 'text' | 'checkbox' | 'date'
  default_value: string | boolean | null
}

export interface FieldMappingsPayload {
  database_fields?: DatabaseFieldMapping[]
  custom_fields?: CustomFieldMapping[]
}

interface TemplateSearchParams extends PaginationParams {
  category?: string
  is_active?: boolean
  search?: string
}

interface TemplateMetadata {
  name: string
  description?: string
  category?: string
  requires_policy?: boolean
  show_coverages?: boolean
  show_certificate_holder?: boolean
  show_named_insured?: boolean
}

interface TableInfo {
  name: string
  label: string
  description?: string
}

interface FieldInfo {
  name: string
  type: string
  description?: string
}

interface GenerateDocumentParams {
  client_code?: string
  policy_id?: number
  custom_values?: Record<string, any>
  output_format?: 'docx' | 'pdf' | 'both'
  save_to_client?: boolean
}

interface GenerateDocumentResponse {
  document_id?: number
  docx_path?: string
  pdf_path?: string
  filename: string
  message: string
}

export type { GenerateDocumentResponse }

interface GenerationLogParams extends PaginationParams {
  success?: boolean
}

interface GenerationLog {
  id: number
  template_id: number
  client_code?: string
  policy_id?: number
  success: boolean
  error_message?: string
  created_at: string
  created_by?: string
}

interface PreviewData {
  client?: Record<string, any>
  policy?: Record<string, any>
}

/**
 * Get all document templates
 */
export const getTemplates = async (params: TemplateSearchParams = {}): Promise<PaginatedResponse<DocumentTemplate>> => {
  const response = await apiClient.get<PaginatedResponse<DocumentTemplate>>('/api/document-templates', { params })
  return response.data
}

/**
 * Upload a new template file
 */
export const uploadTemplate = async (file: File, metadata: TemplateMetadata): Promise<DocumentTemplate> => {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('name', metadata.name)
  if (metadata.description) formData.append('description', metadata.description)
  if (metadata.category) formData.append('category', metadata.category)
  if (metadata.requires_policy !== undefined) {
    formData.append('requires_policy', String(metadata.requires_policy))
  }
  if (metadata.show_coverages !== undefined) {
    formData.append('show_coverages', String(metadata.show_coverages))
  }
  if (metadata.show_certificate_holder !== undefined) {
    formData.append('show_certificate_holder', String(metadata.show_certificate_holder))
  }
  if (metadata.show_named_insured !== undefined) {
    formData.append('show_named_insured', String(metadata.show_named_insured))
  }

  const response = await apiClient.post<DocumentTemplate>('/api/document-templates/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })

  return response.data
}

/**
 * Get a specific template by ID
 */
export const getTemplate = async (templateId: number): Promise<DocumentTemplate> => {
  const response = await apiClient.get<DocumentTemplate>(`/api/document-templates/${templateId}`)
  return response.data
}

/**
 * Update template metadata
 */
export const updateTemplate = async (templateId: number, data: Partial<DocumentTemplate>): Promise<DocumentTemplate> => {
  const response = await apiClient.put<DocumentTemplate>(`/api/document-templates/${templateId}`, data)
  return response.data
}

/**
 * Delete a template (soft delete - sets is_active to false)
 */
export const deleteTemplate = async (templateId: number): Promise<{ message: string }> => {
  const response = await apiClient.delete<{ message: string }>(`/api/document-templates/${templateId}`)
  return response.data
}

/**
 * Update template field mappings
 */
export const updateFieldMappings = async (templateId: number, mappings: FieldMappingsPayload): Promise<DocumentTemplate> => {
  const response = await apiClient.post<DocumentTemplate>(`/api/document-templates/${templateId}/field-mappings`, mappings)
  return response.data
}

/**
 * Get available database tables for field mapping
 */
export const getAvailableTables = async (): Promise<TableInfo[]> => {
  const response = await apiClient.get<{ tables: TableInfo[] }>('/api/template-fields/available-tables')
  return response.data.tables
}

/**
 * Get fields for a specific table
 */
export const getTableFields = async (tableName: string): Promise<FieldInfo[]> => {
  const response = await apiClient.get<{ fields: FieldInfo[] }>(`/api/template-fields/table/${tableName}/fields`)
  return response.data.fields
}

/**
 * Generate a document from a template
 */
export const generateDocument = async (templateId: number, params: GenerateDocumentParams): Promise<GenerateDocumentResponse> => {
  const response = await apiClient.post<GenerateDocumentResponse>(`/api/document-templates/${templateId}/generate`, params)
  return response.data
}

/**
 * Get generation history for a template
 */
export const getGenerationHistory = async (templateId: number, params: GenerationLogParams = {}): Promise<PaginatedResponse<GenerationLog>> => {
  const response = await apiClient.get<PaginatedResponse<GenerationLog>>(`/api/document-templates/${templateId}/generations`, { params })
  return response.data
}

/**
 * Get preview data for template generation
 */
export const getPreviewData = async (clientCode: string, policyId: number | null = null): Promise<PreviewData> => {
  // TODO: Create a dedicated preview endpoint
  // For now, return a placeholder
  return {
    client: { customer_code: clientCode },
    policy: policyId ? { id: policyId } : undefined,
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
