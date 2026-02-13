/**
 * Template Management Service
 * API calls for modular document system (Phase 2 backend)
 */

import api from './api'
import type { AxiosResponse } from 'axios'

const BASE_URL = '/template-management'

interface Template {
  id: number
  name: string
  description?: string
  file_path: string
  detected_placeholders?: string[]
  is_active: boolean
  created_at: string
  updated_at: string
}

interface Component {
  id: number
  name: string
  section_type: string
  section_code: string
  data_schema?: Record<string, any>
  is_active: boolean
}

interface Section {
  id: number
  name: string
  component_code: string
  order_index: number
  is_required: boolean
  is_active: boolean
}

interface Coverage {
  id: number
  name: string
  code: string
  description?: string
  is_standard: boolean
  is_active: boolean
}

interface ApplicationType {
  id: number
  name: string
  code: string
  description?: string
  is_active: boolean
}

interface ComponentLinkConfig {
  order_index?: number
  is_required?: boolean
  config?: Record<string, any>
}

interface ValidationResult {
  valid: boolean
  errors?: Array<{ field: string; message: string }>
}

interface SearchParams {
  is_active?: boolean
  search?: string
  page?: number
  per_page?: number
}

export const templateManagementService = {
  // ==================== Templates ====================
  
  /**
   * Get all templates
   */
  async getTemplates(params: SearchParams = {}): Promise<Template[]> {
    const response: AxiosResponse<Template[]> = await api.get(`${BASE_URL}/templates`, { params })
    return response.data
  },

  /**
   * Get single template by ID
   */
  async getTemplate(id: number): Promise<Template> {
    const response: AxiosResponse<Template> = await api.get(`${BASE_URL}/templates/${id}`)
    return response.data
  },

  /**
   * Upload new template
   */
  async uploadTemplate(formData: FormData): Promise<Template> {
    const response: AxiosResponse<Template> = await api.post(`${BASE_URL}/templates`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  /**
   * Update template metadata
   */
  async updateTemplate(id: number, data: Partial<Template>): Promise<Template> {
    const response: AxiosResponse<Template> = await api.put(`${BASE_URL}/templates/${id}`, data)
    return response.data
  },

  /**
   * Re-extract placeholders from template file
   */
  async extractPlaceholders(id: number): Promise<{ placeholders: string[] }> {
    const response = await api.post(`${BASE_URL}/templates/${id}/placeholders`)
    return response.data
  },

  /**
   * Delete template (soft delete)
   */
  async deleteTemplate(id: number): Promise<{ message: string }> {
    const response = await api.delete(`${BASE_URL}/templates/${id}`)
    return response.data
  },

  // ==================== Components (SectionLibrary - Forms/Tables) ====================
  
  /**
   * Get all components (sections from library)
   */
  async getComponents(params: SearchParams = {}): Promise<Component[]> {
    const response: AxiosResponse<Component[]> = await api.get(`${BASE_URL}/section-library`, { params })
    return response.data
  },

  /**
   * Get single component by ID
   */
  async getComponent(id: number): Promise<Component> {
    const response: AxiosResponse<Component> = await api.get(`${BASE_URL}/section-library/${id}`)
    return response.data
  },

  /**
   * Create new component
   */
  async createComponent(data: Partial<Component>): Promise<Component> {
    const response: AxiosResponse<Component> = await api.post(`${BASE_URL}/section-library`, data)
    return response.data
  },

  /**
   * Update component
   */
  async updateComponent(id: number, data: Partial<Component>): Promise<Component> {
    const response: AxiosResponse<Component> = await api.put(`${BASE_URL}/section-library/${id}`, data)
    return response.data
  },

  /**
   * Delete component (soft delete)
   */
  async deleteComponent(id: number): Promise<{ message: string }> {
    const response = await api.delete(`${BASE_URL}/section-library/${id}`)
    return response.data
  },

  /**
   * Get component usage (which wizard steps use this)
   */
  async getComponentUsage(id: number): Promise<{ usage: Array<{ id: number; name: string }> }> {
    const response = await api.get(`${BASE_URL}/section-library/${id}/usage`)
    return response.data
  },

  // ==================== Sections (ApplicationComponents - Wizard Steps) ====================
  
  /**
   * Get all sections (wizard steps)
   */
  async getSections(params: SearchParams = {}): Promise<Section[]> {
    const response: AxiosResponse<Section[]> = await api.get(`${BASE_URL}/components`, { params })
    return response.data
  },

  /**
   * Get single section by ID
   */
  async getSection(id: number): Promise<Section> {
    const response: AxiosResponse<Section> = await api.get(`${BASE_URL}/components/${id}`)
    return response.data
  },

  /**
   * Get section components (linked forms/tables in this step)
   */
  async getSectionComponents(id: number): Promise<{ components: Component[] }> {
    const response = await api.get(`${BASE_URL}/components/${id}/components`)
    return response.data
  },

  /**
   * Create new section
   */
  async createSection(data: Partial<Section>): Promise<Section> {
    const response: AxiosResponse<Section> = await api.post(`${BASE_URL}/components`, data)
    return response.data
  },

  /**
   * Update section
   */
  async updateSection(id: number, data: Partial<Section>): Promise<Section> {
    const response: AxiosResponse<Section> = await api.put(`${BASE_URL}/components/${id}`, data)
    return response.data
  },

  /**
   * Delete section (soft delete)
   */
  async deleteSection(id: number): Promise<{ message: string }> {
    const response = await api.delete(`${BASE_URL}/components/${id}`)
    return response.data
  },

  /**
   * Link component to section
   */
  async linkComponent(sectionId: number, componentId: number, config: ComponentLinkConfig): Promise<{ message: string }> {
    const response = await api.post(
      `${BASE_URL}/components/${sectionId}/sections/${componentId}`,
      config
    )
    return response.data
  },

  /**
   * Unlink component from section
   */
  async unlinkComponent(sectionId: number, componentId: number): Promise<{ message: string }> {
    const response = await api.delete(
      `${BASE_URL}/components/${sectionId}/sections/${componentId}`
    )
    return response.data
  },

  // ==================== Coverages ====================
  
  /**
   * Get all coverages
   */
  async getCoverages(params: SearchParams = {}): Promise<Coverage[]> {
    const response: AxiosResponse<Coverage[]> = await api.get(`${BASE_URL}/coverages`, { params })
    return response.data
  },

  /**
   * Get single coverage by ID
   */
  async getCoverage(id: number): Promise<Coverage> {
    const response: AxiosResponse<Coverage> = await api.get(`${BASE_URL}/coverages/${id}`)
    return response.data
  },

  /**
   * Create new coverage
   */
  async createCoverage(data: Partial<Coverage>): Promise<Coverage> {
    const response: AxiosResponse<Coverage> = await api.post(`${BASE_URL}/coverages`, data)
    return response.data
  },

  /**
   * Update coverage
   */
  async updateCoverage(id: number, data: Partial<Coverage>): Promise<Coverage> {
    const response: AxiosResponse<Coverage> = await api.put(`${BASE_URL}/coverages/${id}`, data)
    return response.data
  },

  /**
   * Delete coverage (soft delete)
   */
  async deleteCoverage(id: number): Promise<{ message: string }> {
    const response = await api.delete(`${BASE_URL}/coverages/${id}`)
    return response.data
  },

  // ==================== Application Types ====================
  
  /**
   * Get all application types
   */
  async getApplicationTypes(params: SearchParams = {}): Promise<ApplicationType[]> {
    const response: AxiosResponse<ApplicationType[]> = await api.get(`${BASE_URL}/application-types`, { params })
    return response.data
  },

  /**
   * Get single application type by ID
   */
  async getApplicationType(id: number): Promise<ApplicationType> {
    const response: AxiosResponse<ApplicationType> = await api.get(`${BASE_URL}/application-types/${id}`)
    return response.data
  },

  /**
   * Get application type by code
   */
  async getApplicationTypeByCode(code: string): Promise<ApplicationType> {
    const response: AxiosResponse<ApplicationType> = await api.get(`${BASE_URL}/application-types/code/${code}`)
    return response.data
  },

  /**
   * Create new application type
   */
  async createApplicationType(data: Partial<ApplicationType>): Promise<ApplicationType> {
    const response: AxiosResponse<ApplicationType> = await api.post(`${BASE_URL}/application-types`, data)
    return response.data
  },

  /**
   * Update application type
   */
  async updateApplicationType(id: number, data: Partial<ApplicationType>): Promise<ApplicationType> {
    const response: AxiosResponse<ApplicationType> = await api.put(`${BASE_URL}/application-types/${id}`, data)
    return response.data
  },

  /**
   * Delete application type (soft delete)
   */
  async deleteApplicationType(id: number): Promise<{ message: string }> {
    const response = await api.delete(`${BASE_URL}/application-types/${id}`)
    return response.data
  },

  /**
   * Generate placeholder reference document for an application type
   */
  async generatePlaceholderReference(id: number): Promise<ArrayBuffer> {
    const response = await api.get(`${BASE_URL}/application-types/${id}/placeholder-reference`, {
      responseType: 'arraybuffer',
    })
    return response.data
  },

  // ==================== Validation ====================
  
  /**
   * Validate section data
   */
  async validateSection(sectionCode: string, data: Record<string, any>): Promise<ValidationResult> {
    const response = await api.post(
      `${BASE_URL}/validate/section/${sectionCode}`,
      data
    )
    return response.data
  },

  /**
   * Validate complete application
   */
  async validateApplication(applicationTypeId: number, data: Record<string, any>): Promise<ValidationResult> {
    const response = await api.post(
      `${BASE_URL}/validate/application/${applicationTypeId}`,
      data
    )
    return response.data
  },

  /**
   * Get section schema
   */
  async getSectionSchema(sectionCode: string): Promise<Record<string, any>> {
    const response = await api.get(`${BASE_URL}/section-schema/${sectionCode}`)
    return response.data
  },
}

export default templateManagementService
