import axios, { type AxiosInstance } from 'axios'
import type { Document, DocumentCategory } from '@/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000'

// Create axios instance with default config
const apiClient: AxiosInstance = axios.create({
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
 * @param categoryType - Filter by category type (client_document, tax_document, general)
 */
export const getCategories = async (categoryType: string = 'client_document'): Promise<DocumentCategory[]> => {
  const params: Record<string, string> = {}
  if (categoryType) {
    params.category_type = categoryType
  }
  const response = await apiClient.get<DocumentCategory[]>('/api/document-categories', { params })
  return response.data
}

/**
 * Create a new document category
 * @param data - Category data (name, description, sort_order, is_active)
 */
export const createCategory = async (data: Partial<DocumentCategory>): Promise<DocumentCategory> => {
  const response = await apiClient.post<DocumentCategory>('/api/document-categories', data)
  return response.data
}

/**
 * Update a document category
 * @param categoryId - Category ID
 * @param data - Category data (name, description, sort_order, is_active)
 */
export const updateCategory = async (categoryId: number, data: Partial<DocumentCategory>): Promise<DocumentCategory> => {
  const response = await apiClient.put<DocumentCategory>(`/api/document-categories/${categoryId}`, data)
  return response.data
}

/**
 * Delete a document category (only if no documents use it)
 * @param categoryId - Category ID
 */
export const deleteCategory = async (categoryId: number): Promise<{ message: string }> => {
  const response = await apiClient.delete<{ message: string }>(`/api/document-categories/${categoryId}`)
  return response.data
}

/**
 * Toggle a category's active status
 * @param categoryId - Category ID
 */
export const toggleCategoryActive = async (categoryId: number): Promise<DocumentCategory> => {
  const response = await apiClient.post<DocumentCategory>(`/api/document-categories/${categoryId}/toggle-active`)
  return response.data
}

interface CategoryOrder {
  id: number
  sort_order: number
}

/**
 * Batch update category sort orders
 * @param categories - Array of {id, sort_order} objects
 */
export const reorderCategories = async (categories: CategoryOrder[]): Promise<{ message: string }> => {
  const response = await apiClient.post<{ message: string }>('/api/document-categories/reorder', { categories })
  return response.data
}

/**
 * Get all document categories including inactive ones
 */
export const getAllCategories = async (): Promise<DocumentCategory[]> => {
  const response = await apiClient.get<DocumentCategory[]>('/api/document-categories?active_only=false')
  return response.data
}

interface DocumentSearchParams {
  category_id?: number
  policy_id?: number
  document_type?: string
}

/**
 * Get all documents for a client
 * @param customerCode - Client customer code
 * @param params - Query parameters (category_id, policy_id, document_type)
 */
export const getClientDocuments = async (customerCode: string, params: DocumentSearchParams = {}): Promise<Document[]> => {
  const response = await apiClient.get<Document[]>(`/api/clients/${customerCode}/documents`, { params })
  return response.data
}

/**
 * Upload a document for a client
 * @param customerCode - Client customer code
 * @param formData - Form data with file, category_id, policy_id, notes
 */
export const uploadDocument = async (customerCode: string, formData: FormData): Promise<Document> => {
  const response = await apiClient.post<Document>(`/api/clients/${customerCode}/documents`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
  return response.data
}

/**
 * Get document metadata
 * @param documentId - Document ID
 */
export const getDocument = async (documentId: number): Promise<Document> => {
  const response = await apiClient.get<Document>(`/api/documents/${documentId}`)
  return response.data
}

/**
 * Download a document file
 * @param documentId - Document ID
 * @returns File blob
 */
export const downloadDocument = async (documentId: number): Promise<Blob> => {
  const response = await apiClient.get<Blob>(`/api/documents/${documentId}/download`, {
    responseType: 'blob',
  })
  return response.data
}

/**
 * Update document metadata
 * @param documentId - Document ID
 * @param data - Update data (category_id, notes)
 */
export const updateDocument = async (documentId: number, data: Partial<Document>): Promise<Document> => {
  const response = await apiClient.put<Document>(`/api/documents/${documentId}`, data)
  return response.data
}

/**
 * Delete a document
 * @param documentId - Document ID
 */
export const deleteDocument = async (documentId: number): Promise<{ message: string }> => {
  const response = await apiClient.delete<{ message: string }>(`/api/documents/${documentId}`)
  return response.data
}

/**
 * Reassign document to a different policy
 * @param documentId - Document ID
 * @param policyId - New policy ID (null for general)
 */
export const reassignDocument = async (documentId: number, policyId: number | null): Promise<Document> => {
  const response = await apiClient.post<Document>(`/api/documents/${documentId}/reassign`, {
    policy_id: policyId,
  })
  return response.data
}

interface ScanResult {
  files: Array<{
    filename: string
    file_path: string
    file_size: number
    mime_type?: string
    policy_id?: number | null
    suggested_category?: number | null
  }>
  count: number
  success: boolean
}

/**
 * Scan client directory for untracked documents
 * @param customerCode - Client customer code
 */
export const scanClientDocuments = async (customerCode: string): Promise<ScanResult> => {
  const response = await apiClient.get<ScanResult>(`/api/clients/${customerCode}/documents/scan`)
  return response.data
}

interface ImportData {
  files: Array<{
    filename: string
    category_id?: number
    policy_id?: number
    notes?: string
  }>
}

interface ImportResult {
  imported: number
  failed: number
  errors?: string[]
}

/**
 * Import manually saved documents into database
 * @param customerCode - Client customer code
 * @param data - Import data with array of files
 */
export const importClientDocuments = async (customerCode: string, data: ImportData): Promise<ImportResult> => {
  const response = await apiClient.post<ImportResult>(`/api/clients/${customerCode}/documents/import`, data)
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
