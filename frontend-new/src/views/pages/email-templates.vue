<script setup lang="ts">

import { ref, computed, onMounted } from 'vue'
import { emailTemplateApi } from '@/services/api'
import VariableReference from '@/components/VariableReference.vue'

const loading = ref(false)
const activeTemplate = ref('renewal')
const showPreview = ref(false)
const showNewTemplateDialog = ref(false)
const showVariableReference = ref(false)
const newTemplateName = ref('')
const newTemplateKey = ref('')
const subjectFieldRef = ref<any>(null)
const bodyFieldRef = ref<any>(null)

// Templates are loaded from API on mount
const templates = ref<Record<string, any>>({})

const templateList = computed(() => {
  return Object.keys(templates.value).map(key => {
    const template = templates.value[key]
    // Get icon and color from defaults if available
    const defaultIcon = getTemplateIcon(key)
    return {
      value: key,
      title: template.name,
      icon: defaultIcon.icon,
      color: defaultIcon.color
    }
  })
})

const getTemplateIcon = (key: string) => {
  const iconMap: Record<string, { icon: string; color: string }> = {
    renewal: { icon: 'lucide:bell-ring', color: 'warning' },
    crossSellAuto: { icon: 'lucide:car', color: 'primary' },
    crossSellHome: { icon: 'lucide:home', color: 'success' },
    commercial: { icon: 'lucide:building', color: 'purple' },
    referralRequest: { icon: 'lucide:user-check', color: 'info' }
  }
  return iconMap[key] || { icon: 'lucide:mail', color: 'secondary' }
}

const insertVariable = (variable: string) => {
  // Insert variable at cursor position in the body textarea
  const textarea = bodyFieldRef.value?.$el?.querySelector('textarea')
  if (textarea) {
    const start = textarea.selectionStart
    const end = textarea.selectionEnd
    const template = templates.value[activeTemplate.value]
    const text = template.body
    
    template.body = text.substring(0, start) + variable + text.substring(end)
    
    // Set cursor position after inserted variable
    setTimeout(() => {
      textarea.focus()
      textarea.setSelectionRange(start + variable.length, start + variable.length)
    }, 0)
  }
}

const loadTemplates = async () => {
  loading.value = true
  try {
    const response = await emailTemplateApi.getAll()
    // Convert array to object keyed by template key
    templates.value = {}
    response.data.data.forEach(template => {
      templates.value[template.key] = template
    })
    
    // Set active template to first available if current one doesn't exist
    if (!templates.value[activeTemplate.value]) {
      const keys = Object.keys(templates.value)
      if (keys.length > 0) {
        activeTemplate.value = keys[0] ?? activeTemplate.value
      }
    }
    } catch (error) {
    console.error('Error loading templates:', error)
    alert('Error loading templates')
  } finally {
    loading.value = false
  }
}

const saveTemplate = async () => {
  loading.value = true
  try {
    const template = templates.value[activeTemplate.value]
    await emailTemplateApi.update(activeTemplate.value, {
      name: template.name,
      subject: template.subject,
      body: template.body
    })
    alert('Template saved successfully!')
  } catch (error) {
    const err = error as any
    console.error('Error saving template:', error)
    alert('Error saving template: ' + (err?.response?.data?.error || err?.message))
  } finally {
    loading.value = false
  }
}

const resetTemplate = async () => {
  const template = templates.value[activeTemplate.value]
  if (!template.is_system) {
    alert('Only system templates can be reset to defaults')
    return
  }
  
  if (confirm('Reset this template to default? This cannot be undone.')) {
    loading.value = true
    try {
      const response = await emailTemplateApi.reset(activeTemplate.value)
      templates.value[activeTemplate.value] = response.data
      alert('Template reset successfully!')
    } catch (error) {
      const err = error as any
      console.error('Error resetting template:', error)
      alert('Error resetting template: ' + (err?.response?.data?.error || err?.message))
    } finally {
      loading.value = false
    }
  }
}

const resetAllTemplates = async () => {
  if (confirm('Reset ALL system templates to defaults? This cannot be undone.')) {
    loading.value = true
    try {
      const systemTemplates = Object.entries(templates.value)
        .filter(([_key, template]) => (template as any).is_system)
        .map(([key]) => key)
      
      for (const key of systemTemplates) {
        await emailTemplateApi.reset(key)
      }
      
      // Reload all templates
      await loadTemplates()
      alert('All system templates reset successfully!')
    } catch (error) {
      const err = error as any
      console.error('Error resetting templates:', error)
      alert('Error resetting templates: ' + (err?.response?.data?.error || err?.message))
    } finally {
      loading.value = false
    }
  }
}

const createNewTemplate = async () => {
  if (!newTemplateKey.value || !newTemplateName.value) {
    alert('Please enter both key and name')
    return
  }
  
  // Check if key already exists
  if (templates.value[newTemplateKey.value]) {
    alert('A template with this key already exists')
    return
  }
  
  loading.value = true
  try {
    const response = await emailTemplateApi.create({
      key: newTemplateKey.value,
      name: newTemplateName.value,
      subject: 'New Template Subject',
      body: 'Enter your email template body here.\n\nYou can use variables like {client_name}, {first_name}, etc.'
    })
    
    // Add to templates
    templates.value[response.data.key] = response.data
    
    // Switch to new template
    activeTemplate.value = response.data.key
    
    // Reset dialog
    showNewTemplateDialog.value = false
    newTemplateKey.value = ''
    newTemplateName.value = ''
    
    alert('Template created successfully!')
  } catch (error) {
    const err = error as any
    console.error('Error creating template:', error)
    alert('Error creating template: ' + (err?.response?.data?.error || err?.message))
  } finally {
    loading.value = false
  }
}

const deleteTemplate = async () => {
  if (Object.keys(templates.value).length === 1) {
    alert('Cannot delete the last template')
    return
  }
  
  const template = templates.value[activeTemplate.value]
  if (template.is_system) {
    alert('Cannot delete system templates')
    return
  }
  
  if (confirm(`Delete template "${template.name}"? This cannot be undone.`)) {
    loading.value = true
    try {
      await emailTemplateApi.delete(activeTemplate.value)
      
      // Remove from local templates
      delete templates.value[activeTemplate.value]
      
      // Switch to first available template
      const firstKey = Object.keys(templates.value)[0]
      if (firstKey) activeTemplate.value = firstKey
      
      alert('Template deleted successfully!')
    } catch (error) {
      const err = error as any
      console.error('Error deleting template:', error)
      alert('Error deleting template: ' + (err?.response?.data?.error || err?.message))
    } finally {
      loading.value = false
    }
  }
}

const previewSampleText = ref('')
const previewSubjectText = ref('')

const generatePreview = async () => {
  loading.value = true
  try {
    const response = await emailTemplateApi.preview(activeTemplate.value, {
      use_sample_data: true
    })
    
    previewSubjectText.value = (response.data as any).subject
    previewSampleText.value = (response.data as any).body
    showPreview.value = true
  } catch (error) {
    const err = error as any
    console.error('Error generating preview:', error)
    alert('Error generating preview: ' + (err?.response?.data?.error || err?.message))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadTemplates()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div>
          <VIcon icon="lucide:mail" class="me-2" />
          Email Templates
        </div>
        <div class="d-flex gap-2">
          <VBtn
            color="success"
            variant="outlined"
            prepend-icon="lucide:plus"
            @click="showNewTemplateDialog = true"
          >
            New Template
          </VBtn>
          <VBtn
            color="warning"
            variant="outlined"
            prepend-icon="lucide:rotate-ccw"
            @click="resetAllTemplates"
          >
            Reset All
          </VBtn>
          <VBtn
            color="primary"
            prepend-icon="lucide:save"
            @click="saveTemplate"
            :loading="loading"
          >
            Save Current Template
          </VBtn>
        </div>
      </VCardTitle>
      
      <VCardText>
        <VRow>
          <!-- Template Selection Sidebar -->
          <VCol cols="12" md="3">
            <div class="text-label-large mb-3">Select Template</div>
            <VList>
              <VListItem
                v-for="template in templateList"
                :key="template.value"
                :active="activeTemplate === template.value"
                :prepend-icon="template.icon"
                :title="template.title"
                :color="template.color"
                @click="activeTemplate = template.value"
              />
            </VList>
            
            <VDivider class="my-4" />
            
            <div class="d-flex align-center justify-space-between mb-3">
              <div class="text-label-large">Available Variables</div>
            </div>
            
            <VBtn
              block
              color="primary"
              variant="outlined"
              prepend-icon="lucide:code-2"
              @click="showVariableReference = true"
            >
              View All Variables
            </VBtn>
            
            <div class="text-body-small text-medium-emphasis mt-3">
              Click to see all available variables from Client, Policy, and Insurance Company models.
            </div>
          </VCol>
          
          <!-- Template Editor -->
          <VCol cols="12" md="9">
            <VCard v-if="templates[activeTemplate]" flat border>
              <VCardTitle class="d-flex align-center justify-space-between">
                <div>{{ templates[activeTemplate].name }}</div>
                <div class="d-flex gap-2">
                  <VBtn
                    v-if="!templates[activeTemplate].is_system"
                    color="error"
                    variant="outlined"
                    size="small"
                    prepend-icon="lucide:trash-2"
                    @click="deleteTemplate"
                  >
                    Delete
                  </VBtn>
                  <VBtn
                    color="info"
                    variant="outlined"
                    prepend-icon="lucide:eye"
                    @click="generatePreview"
                  >
                    Preview
                  </VBtn>
                  <VBtn
                    v-if="templates[activeTemplate].is_system"
                    color="warning"
                    variant="outlined"
                    prepend-icon="lucide:rotate-ccw"
                    @click="resetTemplate"
                  >
                    Reset
                  </VBtn>
                  <VBtn
                    color="primary"
                    prepend-icon="lucide:save"
                    @click="saveTemplate"
                    :loading="loading"
                  >
                    Save
                  </VBtn>
                </div>
              </VCardTitle>
              
              <VCardText>
                <VTextField
                  ref="subjectFieldRef"
                  v-model="templates[activeTemplate].subject"
                  label="Email Subject"
                  variant="outlined"
                  class="mb-4"
                />
                
                <div class="d-flex align-center justify-space-between mb-2">
                  <label class="text-body-medium text-medium-emphasis">Email Body</label>
                  <VBtn
                    size="small"
                    variant="outlined"
                    prepend-icon="lucide:code-2"
                    @click="showVariableReference = true"
                  >
                    Insert Variable
                  </VBtn>
                </div>
                
                <VTextarea
                  ref="bodyFieldRef"
                  v-model="templates[activeTemplate].body"
                  variant="outlined"
                  rows="20"
                  hint="Use variables like {client_name}, {first_name}, etc. to personalize emails. Click 'Insert Variable' to see all available options."
                  persistent-hint
                />
              </VCardText>
            </VCard>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>
    
    <!-- Preview Dialog -->
    <VDialog v-model="showPreview" max-width="800">
      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between">
          <div>
            <VIcon icon="lucide:eye" class="me-2" />
            Preview with Sample Data
          </div>
          <VBtn
            icon
            variant="text"
            @click="showPreview = false"
          >
            <VIcon icon="lucide:x" />
          </VBtn>
        </VCardTitle>
        
        <VCardText>
          <div class="mb-4">
            <div class="text-label-large mb-2">Subject:</div>
            <div class="pa-3 bg-surface-variant rounded">
              {{ previewSubjectText }}
            </div>
          </div>
          
          <div>
            <div class="text-label-large mb-2">Body:</div>
            <div class="pa-3 bg-surface-variant rounded" style="white-space: pre-wrap; font-family: monospace;">{{ previewSampleText }}</div>
          </div>
        </VCardText>
        
        <VCardActions>
          <VSpacer />
          <VBtn @click="showPreview = false">Close</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
    
    <!-- New Template Dialog -->
    <VDialog v-model="showNewTemplateDialog" max-width="600">
      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between">
          <div>
            <VIcon icon="lucide:plus" class="me-2" />
            Create New Template
          </div>
          <VBtn
            icon
            variant="text"
            @click="showNewTemplateDialog = false"
          >
            <VIcon icon="lucide:x" />
          </VBtn>
        </VCardTitle>
        
        <VCardText>
          <VTextField
            v-model="newTemplateKey"
            label="Template Key"
            placeholder="e.g., customTemplate1"
            hint="Unique identifier (no spaces, use camelCase)"
            persistent-hint
            class="mb-4"
          />
          
          <VTextField
            v-model="newTemplateName"
            label="Template Name"
            placeholder="e.g., Custom Follow-Up Email"
            hint="Display name for the template"
            persistent-hint
          />
        </VCardText>
        
        <VCardActions>
          <VSpacer />
          <VBtn
            @click="showNewTemplateDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="success"
            @click="createNewTemplate"
          >
            Create
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
    
    <!-- Variable Reference Dialog -->
    <VariableReference
      v-model="showVariableReference"
      @insert="insertVariable"
    />
  </div>
</template>
