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

  updateSection(id: number, data: { order_priority: number }) {
    return api.put(`/template-management/components/${id}`, data)
  },
}
