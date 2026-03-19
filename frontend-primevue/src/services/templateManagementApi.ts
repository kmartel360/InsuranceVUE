import { api } from '@/services/api'

// ─── Raw API shapes ────────────────────────────────────────────────────────────

export interface RawStep {
  id: number
  name: string
  code?: string
  description?: string
  order_priority: number
  is_active?: boolean
}

export interface RawComponent {
  id: number
  name: string
  section_type?: string
  code?: string
  is_active?: boolean
}

export interface FieldDef {
  name: string
  label: string
  type: string
  required?: boolean
  md?: number
  options?: string[]
  conditional?: {
    field: string
    operator: string
    value: string
  }
  // UI-only helpers (not sent to API)
  optionsStr?: string
  showConditions?: boolean
}

export interface LibraryComponent {
  id: number
  name: string
  code?: string
  section_type?: string
  description?: string
  icon?: string
  field_schema?: {
    version?: string
    type?: string
    fields: FieldDef[]
  }
  default_props?: Record<string, unknown>
  placeholder_map?: Record<string, unknown>
  vue_component_name?: string | null
  is_active?: boolean
}

export interface SectionTemplate {
  id: number
  name: string
  description?: string
  category?: string
  file_path?: string
  placeholder_count?: number
  placeholders?: string[]
  is_active: boolean
  created_at?: string
}

export interface HydratedStep extends RawStep {
  children: LibraryComponent[]
}

export interface WizardConfigStep {
  step_id: number
  name: string
  components: number[]
}

export interface WizardConfig {
  steps?: WizardConfigStep[]
}

export interface ApplicationType {
  id: number
  name: string
  code: string
  description?: string
  is_active: boolean
  enabled_components?: number[]
  available_coverages?: string[] | null
  wizard_config?: WizardConfig | null
}

// ─── UI-extended types (include/exclude flags added by the page) ───────────────

export interface WizardComponent extends RawComponent {
  included: boolean
}

export interface WizardStep extends RawStep {
  included: boolean
  children: WizardComponent[]
}

// ─── Response envelopes ────────────────────────────────────────────────────────

interface GetApplicationTypesResponse {
  application_types: ApplicationType[]
}

interface GetSectionsResponse {
  steps: RawStep[]
}

interface GetSectionComponentsResponse {
  components: RawComponent[]
}

interface GetLibraryComponentsResponse {
  components: LibraryComponent[]
}

interface GetTemplatesResponse {
  templates: SectionTemplate[]
  pagination?: { total: number; pages: number; page: number; per_page: number }
}

// ─── Request payloads ──────────────────────────────────────────────────────────

export interface UpdateApplicationTypePayload {
  enabled_components?: number[]
  wizard_config?: WizardConfig
  available_coverages?: string[]
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const templateManagementApi = {
  getApplicationTypes(params: { is_active?: boolean } = {}) {
    return api.get<GetApplicationTypesResponse>('/template-management/application-types', { params })
  },

  getSections(params: { is_active?: boolean } = {}) {
    return api.get<GetSectionsResponse>('/template-management/components', { params })
  },

  getSectionComponents(stepId: number) {
    return api.get<GetSectionComponentsResponse>(`/template-management/components/${stepId}/components`)
  },

  createApplicationType(formData: FormData) {
    return api.post<ApplicationType>('/template-management/application-types', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  updateApplicationType(id: number, data: UpdateApplicationTypePayload) {
    return api.put<ApplicationType>(`/template-management/application-types/${id}`, data)
  },

  deleteApplicationType(id: number) {
    return api.delete(`/template-management/application-types/${id}`)
  },

  generatePlaceholderReference(id: number) {
    return api.get<ArrayBuffer>(
      `/template-management/application-types/${id}/placeholder-reference`,
      { responseType: 'arraybuffer' },
    )
  },

  updateSection(id: number, data: Partial<RawStep>) {
    return api.put<RawStep>(`/template-management/components/${id}`, data)
  },

  createSection(data: Partial<RawStep>) {
    return api.post<RawStep>('/template-management/components', data)
  },

  deleteSection(id: number) {
    return api.delete(`/template-management/components/${id}`)
  },

  // ─── Library Components (section-library) ───────────────────────────────────

  getComponents(params: { is_active?: boolean; search?: string; per_page?: number } = {}) {
    return api.get<GetLibraryComponentsResponse>('/template-management/section-library', { params })
  },

  createComponent(data: Partial<LibraryComponent>) {
    return api.post<LibraryComponent>('/template-management/section-library', data)
  },

  updateComponent(id: number, data: Partial<LibraryComponent>) {
    return api.put<LibraryComponent>(`/template-management/section-library/${id}`, data)
  },

  deleteComponent(id: number) {
    return api.delete(`/template-management/section-library/${id}`)
  },

  linkComponent(
    stepId: number,
    data: { component_id: number; order_position?: number; is_required?: boolean },
  ) {
    return api.post(`/template-management/components/${stepId}/components`, data)
  },

  unlinkComponent(stepId: number, componentId: number) {
    return api.delete(`/template-management/components/${stepId}/components/${componentId}`)
  },

  // ─── Word Template management ────────────────────────────────────────────────

  getTemplates(
    params: {
      search?: string
      category?: string
      is_active?: boolean
      per_page?: number
      page?: number
    } = {},
  ) {
    return api.get<GetTemplatesResponse>('/template-management/templates', { params })
  },

  uploadTemplate(formData: FormData) {
    return api.post<SectionTemplate>('/template-management/templates', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  updateTemplate(
    id: number,
    data: { name?: string; description?: string; category?: string; is_active?: boolean },
  ) {
    return api.put<SectionTemplate>(`/template-management/templates/${id}`, data)
  },

  deleteTemplate(id: number) {
    return api.delete(`/template-management/templates/${id}`)
  },

  extractTemplatePlaceholders(id: number) {
    return api.post<{ placeholders: string[] }>(`/template-management/templates/${id}/placeholders`)
  },

  getTemplateStats() {
    return api.get<{
      templates: number
      components: number
      sections: number
      application_types: number
    }>('/template-management/stats')
  },
}
