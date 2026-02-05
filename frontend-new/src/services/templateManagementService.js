/**
 * Template Management Service
 * API calls for modular document system (Phase 2 backend)
 */

import api from './api'

const BASE_URL = '/template-management'

export const templateManagementService = {
  // ==================== Templates ====================
  
  /**
   * Get all templates
   */
  async getTemplates(params = {}) {
    const response = await api.get(`${BASE_URL}/templates`, { params })
    return response.data
  },

  /**
   * Get single template by ID
   */
  async getTemplate(id) {
    const response = await api.get(`${BASE_URL}/templates/${id}`)
    return response.data
  },

  /**
   * Upload new template
   */
  async uploadTemplate(formData) {
    const response = await api.post(`${BASE_URL}/templates`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  /**
   * Update template metadata
   */
  async updateTemplate(id, data) {
    const response = await api.put(`${BASE_URL}/templates/${id}`, data)
    return response.data
  },

  /**
   * Re-extract placeholders from template file
   */
  async extractPlaceholders(id) {
    const response = await api.post(`${BASE_URL}/templates/${id}/placeholders`)
    return response.data
  },

  /**
   * Delete template (soft delete)
   */
  async deleteTemplate(id) {
    const response = await api.delete(`${BASE_URL}/templates/${id}`)
    return response.data
  },

  // ==================== Components (SectionLibrary - Forms/Tables) ====================
  // Maps to /section-library backend endpoint
  
  /**
   * Get all components (sections from library)
   */
  async getComponents(params = {}) {
    const response = await api.get(`${BASE_URL}/section-library`, { params })
    return response.data
  },

  /**
   * Get single component by ID
   */
  async getComponent(id) {
    const response = await api.get(`${BASE_URL}/section-library/${id}`)
    return response.data
  },

  /**
   * Create new component
   */
  async createComponent(data) {
    const response = await api.post(`${BASE_URL}/section-library`, data)
    return response.data
  },

  /**
   * Update component
   */
  async updateComponent(id, data) {
    const response = await api.put(`${BASE_URL}/section-library/${id}`, data)
    return response.data
  },

  /**
   * Delete component (soft delete)
   */
  async deleteComponent(id) {
    const response = await api.delete(`${BASE_URL}/section-library/${id}`)
    return response.data
  },

  /**
   * Get component usage (which wizard steps use this)
   */
  async getComponentUsage(id) {
    const response = await api.get(`${BASE_URL}/section-library/${id}/usage`)
    return response.data
  },

  // ==================== Sections (ApplicationComponents - Wizard Steps) ====================
  // Maps to /components backend endpoint
  
  /**
   * Get all sections (wizard steps)
   */
  async getSections(params = {}) {
    const response = await api.get(`${BASE_URL}/components`, { params })
    return response.data
  },

  /**
   * Get single section by ID
   */
  async getSection(id) {
    const response = await api.get(`${BASE_URL}/components/${id}`)
    return response.data
  },

  /**
   * Get section components (linked forms/tables in this step)
   */
  async getSectionComponents(id) {
    const response = await api.get(`${BASE_URL}/components/${id}/components`)
    // Backend likely returns 'components' list via serialization
    return response.data
  },

  /**
   * Create new section
   */
  async createSection(data) {
    const response = await api.post(`${BASE_URL}/components`, data)
    return response.data
  },

  /**
   * Update section
   */
  async updateSection(id, data) {
    const response = await api.put(`${BASE_URL}/components/${id}`, data)
    return response.data
  },

  /**
   * Delete section (soft delete)
   */
  async deleteSection(id) {
    const response = await api.delete(`${BASE_URL}/components/${id}`)
    return response.data
  },

  /**
   * Link component to section
   */
  async linkComponent(sectionId, componentId, config) {
    // sectionId is the Wizard Step (Backend Component)
    // componentId is the Form (Backend Section)
    const response = await api.post(
      `${BASE_URL}/components/${sectionId}/sections/${componentId}`,
      config
    )
    return response.data
  },

  /**
   * Unlink component from section
   */
  async unlinkComponent(sectionId, componentId) {
    const response = await api.delete(
      `${BASE_URL}/components/${sectionId}/sections/${componentId}`
    )
    return response.data
  },

  // ==================== Coverages ====================
  
  /**
   * Get all coverages
   */
  async getCoverages(params = {}) {
    const response = await api.get(`${BASE_URL}/coverages`, { params })
    return response.data
  },

  /**
   * Get single coverage by ID
   */
  async getCoverage(id) {
    const response = await api.get(`${BASE_URL}/coverages/${id}`)
    return response.data
  },

  /**
   * Create new coverage
   */
  async createCoverage(data) {
    const response = await api.post(`${BASE_URL}/coverages`, data)
    return response.data
  },

  /**
   * Update coverage
   */
  async updateCoverage(id, data) {
    const response = await api.put(`${BASE_URL}/coverages/${id}`, data)
    return response.data
  },

  /**
   * Delete coverage (soft delete)
   */
  async deleteCoverage(id) {
    const response = await api.delete(`${BASE_URL}/coverages/${id}`)
    return response.data
  },

  // ==================== Application Types ====================
  
  /**
   * Get all application types
   */
  async getApplicationTypes(params = {}) {
    const response = await api.get(`${BASE_URL}/application-types`, { params })
    return response.data
  },

  /**
   * Get single application type by ID
   */
  async getApplicationType(id) {
    const response = await api.get(`${BASE_URL}/application-types/${id}`)
    return response.data
  },

  /**
   * Get application type by code
   */
  async getApplicationTypeByCode(code) {
    const response = await api.get(`${BASE_URL}/application-types/code/${code}`)
    return response.data
  },

  /**
   * Create new application type
   */
  async createApplicationType(data) {
    const response = await api.post(`${BASE_URL}/application-types`, data)
    return response.data
  },

  /**
   * Update application type
   */
  async updateApplicationType(id, data) {
    const response = await api.put(`${BASE_URL}/application-types/${id}`, data)
    return response.data
  },

  /**
   * Delete application type (soft delete)
   */
  async deleteApplicationType(id) {
    const response = await api.delete(`${BASE_URL}/application-types/${id}`)
    return response.data
  },

  /**
   * Generate placeholder reference document for an application type
   */
  async generatePlaceholderReference(id) {
    const response = await api.get(`${BASE_URL}/application-types/${id}/placeholder-reference`, {
      responseType: 'arraybuffer',
    })
    return response.data
  },

  // ==================== Validation ====================
  
  /**
   * Validate section data
   */
  async validateSection(sectionCode, data) {
    const response = await api.post(
      `${BASE_URL}/validate/section/${sectionCode}`,
      data
    )
    return response.data
  },

  /**
   * Validate complete application
   */
  async validateApplication(applicationTypeId, data) {
    const response = await api.post(
      `${BASE_URL}/validate/application/${applicationTypeId}`,
      data
    )
    return response.data
  },

  /**
   * Get section schema
   */
  async getSectionSchema(sectionCode) {
    const response = await api.get(`${BASE_URL}/section-schema/${sectionCode}`)
    return response.data
  },
}

export default templateManagementService
