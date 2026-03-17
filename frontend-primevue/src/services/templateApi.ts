import { api } from '@/services/api'

// ─── Types ────────────────────────────────────────────────────────────────────

export interface CustomFieldDef {
  name: string
  field_type: 'text' | 'checkbox' | 'date'
  default_value: string | boolean | null
}

export interface DocumentTemplate {
  id: number
  name: string
  description: string | null
  category: string | null
  template_filename: string
  file_size: number | null
  uploaded_at: string | null
  is_active: boolean
  requires_policy: boolean
  show_coverages: boolean
  show_certificate_holder: boolean
  show_named_insured: boolean
  version: number
  field_count?: number
  generation_count?: number
  last_generated_at?: string | null
  /** Parsed when fetching a single template — may be null on list responses */
  field_mappings?: {
    database_fields: Array<{ variable_name: string; source_table: string; source_field: string }>
    custom_fields: CustomFieldDef[]
    extracted_variables: string[]
  } | null
}

export interface GeneratePayload {
  client_code: string
  policy_id?: number | null
  custom_values?: Record<string, string | boolean>
  certificate_holder?: { id: number } | null
  named_insured?: { id: number } | null
  activity_params?: {
    description?: string
    status?: string
    priority?: string
  }
}

export interface GeneratedDocument {
  id: number
  filename: string
  file_size: number | null
  upload_at: string | null
  download_url: string
}

// ─── API ─────────────────────────────────────────────────────────────────────

export const templateApi = {
  /**
   * List all active templates (or all if is_active not specified).
   */
  async list(params: { is_active?: boolean; category?: string; search?: string } = {}): Promise<DocumentTemplate[]> {
    const res = await api.get('/document-templates', { params })
    // Backend returns { templates: [...], total, page, per_page, pages }
    return (res.data as any).templates ?? (res.data as any).data ?? []
  },

  /**
   * Fetch a single template with full field mappings and custom fields.
   */
  async get(id: number): Promise<DocumentTemplate> {
    const res = await api.get(`/document-templates/${id}`)
    return res.data as DocumentTemplate
  },

  /**
   * Generate a document from a template.
   */
  async generate(templateId: number, payload: GeneratePayload): Promise<GeneratedDocument> {
    const res = await api.post(`/document-templates/${templateId}/generate`, payload)
    return (res.data as any).document as GeneratedDocument
  },

  /**
   * Download a generated document and return a Blob for browser download.
   */
  async downloadBlob(documentId: number): Promise<{ blob: Blob; filename: string }> {
    const res = await api.get(`/documents/${documentId}/download`, { responseType: 'blob' })
    // Try to extract filename from Content-Disposition header
    const disposition: string = res.headers['content-disposition'] ?? ''
    const match = disposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/)
    const filename = match ? match[1].replace(/['"]/g, '') : `document_${documentId}.pdf`
    return { blob: res.data as Blob, filename }
  },

  /**
   * Load document categories filtered to client_document type.
   */
  async listCategories(): Promise<Array<{ id: number; name: string; is_active: boolean }>> {
    const res = await api.get('/document-categories', { params: { category_type: 'client_document' } })
    // Backend can return array or { data: [...] }
    const raw = res.data
    return (Array.isArray(raw) ? raw : (raw as any).data ?? []) as Array<{ id: number; name: string; is_active: boolean }>
  },
}
